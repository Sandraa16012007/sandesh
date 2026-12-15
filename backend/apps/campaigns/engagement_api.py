"""Authenticated provider ingestion and token-scoped public actions."""

import hmac
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from redis import Redis
from redis.exceptions import RedisError
from rest_framework import serializers
from rest_framework.exceptions import APIException, NotFound, Throttled
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .distribution_models import CampaignDeliveryAttempt
from .engagement import LINK_OUTCOMES, event_key, link_status, match_brevo, receive_brevo, record_action
from .engagement_links import TOKEN_LENGTH, digest, tracking_url
from .engagement_models import EngagementEvent, EngagementFeedback, EngagementLink

RATE_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], 60) end
return count
"""
METRICS = ("visit", "feedback", "participate", "unsubscribe", "provider_open", "proxy_open", "provider_click")
FIXTURE_RECEIPT_PREFIX = "<sandesh-phase-3b-fixture-"


def private_response(data, status=200):
    return Response(data, status=status, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


class RateServiceUnavailable(APIException):
    status_code = 503
    default_detail = "Engagement submissions are temporarily unavailable."


def limit_public_request(request):
    # Do not trust forwarding headers supplied by an unauthenticated client.
    address = request.META.get("REMOTE_ADDR", "")
    key = f"campaign-engagement:rate:{event_key(settings.SECRET_KEY, address)}"
    try:
        with Redis.from_url(settings.REDIS_URL, socket_timeout=2, socket_connect_timeout=2) as redis:
            if redis.eval(RATE_SCRIPT, 1, key) > 60:
                raise Throttled(wait=60)
    except RedisError as error:
        raise RateServiceUnavailable() from error


class LinkInput(serializers.Serializer):
    token = serializers.RegexField(rf"^[A-Za-z0-9_-]{{{TOKEN_LENGTH}}}\Z", max_length=TOKEN_LENGTH)


class FeedbackInput(LinkInput):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=1000, allow_blank=True, default="")


class ConfirmInput(LinkInput):
    confirm = serializers.BooleanField()

    def validate_confirm(self, value):
        if not value:
            raise serializers.ValidationError("Explicit confirmation is required.")
        return value


class PublicEngagementView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request, action):
        inputs = {"status": LinkInput, "visit": LinkInput, "feedback": FeedbackInput,
                  "participate": ConfirmInput, "unsubscribe": ConfirmInput}
        if action not in inputs:
            raise NotFound()
        limit_public_request(request)
        serializer = inputs[action](data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        token = values.pop("token")
        values.pop("confirm", None)
        if action == "status":
            return private_response(link_status(token))
        return private_response(record_action(token, action, values))


class BrevoCallbackView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request):
        secret = settings.CAMPAIGN_BREVO_WEBHOOK_SECRET
        supplied = request.headers.get("X-Sandesh-Webhook-Secret", "")
        if not secret or not hmac.compare_digest(supplied.encode(), secret.encode()):
            return private_response({"detail": "Callback authentication failed."}, 403)
        if len(request.body) > 32768 or not isinstance(request.data, dict):
            return private_response({"detail": "Invalid callback payload."}, 400)
        event = receive_brevo(request.data)
        matched = bool(event and (event.attempt_id or match_brevo(event.pk)))
        return private_response({"result": "ignored" if event is None else "matched" if matched else "pending"}, 202)


def engagement_summary(campaign, messages, run_id):
    events = EngagementEvent.objects.filter(attempt__message__in=messages)
    metrics = events.filter(kind__in=METRICS, source__in=["public", "brevo"])
    by_message = metrics.values("kind").annotate(count=Count("attempt__message", distinct=True))
    totals = dict.fromkeys(METRICS, 0)
    totals.update({row["kind"]: row["count"] for row in by_message})
    delivery = list(messages.values("channel", "selected_language", "status").order_by(
        "channel", "selected_language", "status",
    ).annotate(count=Count("pk")))
    by_language = metrics.values("channel", "language", "kind").order_by("channel", "language", "kind").annotate(
        count=Count("attempt__message", distinct=True),
    )
    feedback = EngagementFeedback.objects.filter(event__in=events)
    tracking = EngagementLink.objects.filter(attempt__message__in=messages, attempt__status__in=LINK_OUTCOMES)
    provider_attempts = messages.filter(attempts__provider="brevo")
    providers = CampaignDeliveryAttempt.objects.filter(message__in=messages).filter(
        Q(status__in=LINK_OUTCOMES) | Q(submitted_payload__isnull=False),
    ).values_list(
        "message__channel", "submitted_payload__language", "message__selected_language", "provider", "provider_message_id",
    )
    cohorts = {}
    for channel, sent_language, selected_language, provider, receipt in providers.iterator():
        key = (channel, sent_language or selected_language)
        if settings.CAMPAIGN_ENGAGEMENT_FIXTURE and provider == "brevo" and receipt.startswith(FIXTURE_RECEIPT_PREFIX):
            provider = "brevo_fixture"
        cohorts.setdefault(key, set()).add(provider)
    tracked = set(tracking.values_list("attempt__message__channel", "attempt__submitted_payload__language").distinct())
    return {
        "campaign_id": campaign.pk, "run_id": run_id, "as_of": timezone.now(), "delivery": delivery, "metrics": totals,
        "unique_engaged_recipients": metrics.filter(source="public", kind__in=["visit", "feedback", "participate"])
        .values("attempt__message__recipient_id").distinct().count(),
        "by_language": list(by_language),
        "coverage": [
            {"channel": channel, "language": language, "providers": sorted(modes), "tracked_actions": (channel, language) in tracked}
            for (channel, language), modes in sorted(cohorts.items())
        ],
        "ratings": {row["rating"]: row["count"] for row in feedback.values("rating").annotate(count=Count("pk"))},
        "sentiment": {row["sentiment_status"]: row["count"] for row in
                      feedback.values("sentiment_status").annotate(count=Count("pk"))},
        "sentiment_labels": {row["sentiment_label"]: row["count"] for row in feedback.filter(
            sentiment_status="classified",
        ).values("sentiment_label").annotate(count=Count("pk"))},
        "availability": {
            "tracked_actions": tracking.exists(),
            "tracking_configured": bool(tracking_url("EMAIL", "x" * TOKEN_LENGTH)),
            "provider_open_events": events.filter(source="brevo", kind__in=["provider_open", "proxy_open"]).exists(),
            "brevo_callback_configured": bool(settings.CAMPAIGN_BREVO_WEBHOOK_SECRET),
            "brevo_attempts": provider_attempts.exists(),
            "confirmation_channels": list(messages.filter(attempts__provider__in=["mailpit", "brevo"])
                                          .order_by("channel").values_list("channel", flat=True).distinct()),
        },
    }


def fixture_link(message):
    if not settings.CAMPAIGN_ENGAGEMENT_FIXTURE or message.channel != "SMS":
        raise NotFound()
    link = get_object_or_404(
        EngagementLink.objects.select_related("attempt"),
        attempt__message=message, attempt__provider="mock", attempt__status="SIMULATED",
        expires_at__gt=timezone.now(), revoked_at__isnull=True,
    )
    url = (link.attempt.submitted_payload or {}).get("body", "").splitlines()[-1:]
    token = urlsplit(url[0]).fragment if url else ""
    if not re.fullmatch(rf"[A-Za-z0-9_-]{{{TOKEN_LENGTH}}}", token) or digest(token) != link.digest:
        raise NotFound()
    return private_response({"url": url[0]})


def has_fixture_link(attempt):
    return bool(settings.CAMPAIGN_ENGAGEMENT_FIXTURE and attempt and attempt.provider == "mock"
                and attempt.status == "SIMULATED" and attempt.message.channel == "SMS"
                and EngagementLink.objects.filter(attempt=attempt, expires_at__gt=timezone.now(), revoked_at__isnull=True).exists())
