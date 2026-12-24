"""Campaign and run delivery cohorts, counted once per stored message."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import timezone as utc

from django.db.models import Exists, OuterRef, Prefetch, Subquery
from django.db.models.fields.json import KeyTextTransform

from .distribution_models import CampaignDeliveryAttempt, CampaignMessage, DeliveryStatus
from .engagement_api import FIXTURE_RECEIPT_PREFIX
from .engagement_models import EngagementEvent, EngagementFeedback, EngagementLink

PROVIDER_MODES = ("mailpit", "live", "simulated", "fixture", "unavailable")
OFFERED_ACTION = "campaign_engagement"
FEEDBACK_STATES = ("classified", "unclassified", "pending", "failed")
FEEDBACK_LABELS = ("positive", "neutral", "negative", "mixed")
EVIDENCE = ("accepted", "provider_open", "proxy_open", "visit", "feedback", "participate")
SENT_STATUSES = {DeliveryStatus.ACCEPTED, DeliveryStatus.DELIVERED, DeliveryStatus.SIMULATED, DeliveryStatus.UNKNOWN}
RATES = {
    "open_rate": ("delivered_email", "open_eligible", "provider_open"),
    "proxy_open_rate": ("delivered_email", "open_eligible", "proxy_open"),
    "ctr": ("delivered", "link_eligible", "visit"),
    "response_rate": ("delivered", "link_eligible", "feedback"),
    "participation_rate": ("delivered", "link_eligible", "participate"),
}


def reported_attempts():
    events = EngagementEvent.objects.filter(attempt_id=OuterRef("pk"))
    feedback = EngagementFeedback.objects.filter(event__attempt_id=OuterRef("pk"))
    return CampaignDeliveryAttempt.objects.only(
        "id", "message_id", "number", "provider", "provider_message_id", "status",
    ).annotate(
        sent_language=KeyTextTransform("language", "submitted_payload"),
        open_tracking=KeyTextTransform("open_tracking", "submitted_payload"),
        has_payload=Exists(CampaignDeliveryAttempt.objects.filter(pk=OuterRef("pk"), submitted_payload__isnull=False)),
        has_link=Exists(EngagementLink.objects.filter(attempt_id=OuterRef("pk"), action=OFFERED_ACTION)),
        sentiment_status=Subquery(feedback.values("sentiment_status")[:1]),
        sentiment_label=Subquery(feedback.values("sentiment_label")[:1]),
        **{f"has_{kind}": Exists(events.filter(
            source=("public" if kind in {"visit", "feedback", "participate"} else "brevo"), kind=kind,
        ) if kind != "accepted" else events.filter(kind=kind)) for kind in EVIDENCE},
    ).order_by("-number")


def canonical_attempt(message):
    attempts = message.report_attempts
    delivered = next((attempt for attempt in attempts if attempt.status == DeliveryStatus.DELIVERED), None)
    return delivered or next((attempt for attempt in attempts if attempt.has_payload or attempt.status in SENT_STATUSES), None)


def provider_mode(attempt):
    if not attempt:
        return "unavailable"
    if attempt.provider == "brevo":
        return "fixture" if attempt.provider_message_id.startswith(FIXTURE_RECEIPT_PREFIX) else "live"
    return {"mock": "simulated", "mailpit": "mailpit", "textbee": "live"}.get(attempt.provider, "unavailable")


def rate(numerator, denominator, candidates):
    if not candidates:
        return {"state": "no_eligible_data", "numerator": 0, "denominator": 0, "candidate_messages": 0, "value": None}
    if not denominator:
        return {"state": "unavailable", "numerator": None, "denominator": None, "candidate_messages": candidates, "value": None}
    return {"state": "measured", "numerator": numerator, "denominator": denominator, "candidate_messages": candidates,
            "value": round(numerator / denominator, 6)}


@dataclass
class Rollup:
    statuses: Counter = field(default_factory=Counter)
    activity: Counter = field(default_factory=Counter)
    numerators: Counter = field(default_factory=Counter)
    feedback_statuses: Counter = field(default_factory=Counter)
    feedback_labels: Counter = field(default_factory=Counter)
    delivered_recipients: set = field(default_factory=set)

    def count(self, message, attempt):
        self.statuses[message.status] += 1
        delivered = message.status == DeliveryStatus.DELIVERED
        email = message.channel == "EMAIL"
        if delivered:
            self.delivered_recipients.add(message.recipient_id)
            self.activity["delivered"] += 1
            self.activity["delivered_email"] += email
        if not attempt:
            return
        if attempt.has_accepted or attempt.status == DeliveryStatus.ACCEPTED:
            self.activity["provider_accepted"] += 1
        if message.selection == "DEFAULT" and message.status in SENT_STATUSES:
            self.activity["fallback"] += 1
        for kind in EVIDENCE[1:]:
            if getattr(attempt, f"has_{kind}"):
                self.activity[kind] += 1
        if attempt.sentiment_status in FEEDBACK_STATES:
            self.feedback_statuses[attempt.sentiment_status] += 1
        if attempt.sentiment_status == "classified" and attempt.sentiment_label in FEEDBACK_LABELS:
            self.feedback_labels[attempt.sentiment_label] += 1
        if delivered and email and attempt.provider == "brevo" and (
            attempt.open_tracking == "true" or attempt.has_provider_open or attempt.has_proxy_open
        ):
            self.activity["open_eligible"] += 1
            self.numerators["provider_open"] += attempt.has_provider_open
            self.numerators["proxy_open"] += attempt.has_proxy_open
        if delivered and attempt.has_link:
            self.activity["link_eligible"] += 1
            for kind in ("visit", "feedback", "participate"):
                self.numerators[kind] += getattr(attempt, f"has_{kind}")

    def result(self):
        return {
            "messages": sum(self.statuses.values()),
            "delivery_statuses": dict(self.statuses),
            "confirmed_reach": len(self.delivered_recipients),
            "confirmed_deliveries": self.activity["delivered"],
            "provider_accepted": self.activity["provider_accepted"],
            "accepted_only": self.statuses[DeliveryStatus.ACCEPTED],
            "fallback_messages": self.activity["fallback"],
            "engagement": {kind: self.activity[kind] for kind in EVIDENCE[1:]},
            "rates": {name: rate(self.numerators[kind], self.activity[denominator], self.activity[candidates])
                      for name, (candidates, denominator, kind) in RATES.items()},
            "sentiment": {"statuses": {status: self.feedback_statuses[status] for status in FEEDBACK_STATES},
                          "labels": {label: self.feedback_labels[label] for label in FEEDBACK_LABELS}},
        }


def summarize_messages(occurrences, filters):
    messages = CampaignMessage.objects.filter(occurrence__in=occurrences)
    if channel := filters.get("channel"):
        messages = messages.filter(channel=channel)
    messages = messages.select_related("occurrence__schedule__campaign").only(
        "id", "occurrence_id", "occurrence__scheduled_at",
        "occurrence__schedule_id", "occurrence__schedule__campaign_id",
        "occurrence__schedule__campaign__code", "occurrence__schedule__campaign__title",
        "occurrence__schedule__campaign__status", "occurrence__schedule__campaign__audience_count_snapshot",
        "channel", "recipient_id", "status", "selected_language", "selection",
    ).prefetch_related(Prefetch("attempts", queryset=reported_attempts(), to_attr="report_attempts")).order_by("pk")
    overall = Rollup()
    by_channel = defaultdict(Rollup)
    by_language = defaultdict(Rollup)
    by_provider = defaultdict(Rollup)
    by_campaign = defaultdict(Rollup)
    by_date = defaultdict(Rollup)
    by_run = defaultdict(Rollup)
    campaign_meta = {}
    campaign_recipients = defaultdict(set)
    all_targeted_recipients = set()
    for message in messages.iterator(chunk_size=500):
        attempt = canonical_attempt(message)
        mode = provider_mode(attempt)
        language = (attempt.sent_language or message.selected_language) if attempt else ""
        if ("provider_mode" in filters and filters["provider_mode"] != mode
                or "sent_language" in filters and filters["sent_language"] != language):
            continue
        campaign = message.occurrence.schedule.campaign
        campaign_id = campaign.pk
        if campaign_id not in campaign_meta:
            campaign_meta[campaign_id] = {
                "campaign_code": campaign.code,
                "campaign_title": campaign.title,
                "campaign_status": campaign.status,
                "audience_count_snapshot": campaign.audience_count_snapshot,
            }
        campaign_recipients[campaign_id].add(message.recipient_id)
        all_targeted_recipients.add(message.recipient_id)
        date_key = message.occurrence.scheduled_at.astimezone(utc.utc).date().isoformat()
        for bucket in (overall, by_channel[message.channel], by_language[language], by_provider[mode],
                       by_campaign[campaign_id], by_date[date_key], by_run[(campaign_id, message.occurrence_id)]):
            bucket.count(message, attempt)
    return {
        "totals": {**overall.result(), "targeted_recipients": len(all_targeted_recipients)},
        "by_channel": [{"channel": key, **bucket.result()} for key, bucket in sorted(by_channel.items())],
        "by_sent_language": [{"sent_language": key or None, **bucket.result()} for key, bucket in sorted(by_language.items())],
        "by_provider_mode": [{"provider_mode": key, **bucket.result()} for key, bucket in sorted(by_provider.items())],
        "by_date": [{"date": key, **bucket.result()} for key, bucket in sorted(by_date.items())],
        "by_campaign": [
            {
                "campaign_id": key,
                **campaign_meta[key],
                "targeted_recipients": len(campaign_recipients[key]),
                **bucket.result(),
            }
            for key, bucket in sorted(by_campaign.items())
        ],
        "by_run": [{"campaign_id": cid, "run_id": rid, **bucket.result()} for (cid, rid), bucket in sorted(by_run.items())],
    }
