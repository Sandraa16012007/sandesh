"""Campaign-scoped schedule, run, and delivery API."""

from datetime import timezone as utc

from django.db import models, transaction
from django.db.models import Count, Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.permissions import HasCampaignsManage, HasCampaignsView, IsAdminRole, IsCommunicationTeamRole
from apps.audit_logs.constants import AuditAction

from .approval import field_problems
from .distribution_copy import CHANNELS, provider_readiness, reach_estimate
from .distribution_models import CampaignDeliveryAttempt, CampaignMessage, CampaignOccurrence, CampaignSchedule, DeliveryStatus, OccurrenceStatus
from .distribution_schedules import CADENCES, MAX_OCCURRENCES, OPEN_RUNS, cancel_schedule, create_schedule, distribution_audit, reschedule
from .distribution_worker import MAX_ATTEMPTS, retry_message, same_approval
from .engagement_api import engagement_summary, fixture_link, has_fixture_link, private_response
from .engagement_links import TOKEN_LENGTH, tracking_url
from .engagement_models import EngagementLink
from .models import Campaign, CampaignStatus
from .serializers import CampaignDetailSerializer
from .services import Conflict
from .smoke_delivery import SMOKE_PROVIDERS, SmokeError, configured_provider, run_probe
from .views import CampaignPagination


class UTCDateTimeField(serializers.DateTimeField):
    def __init__(self, **kwargs):
        super().__init__(default_timezone=utc.utc, **kwargs)


class DistributionSerializer(serializers.ModelSerializer):
    serializer_field_mapping = {**serializers.ModelSerializer.serializer_field_mapping, models.DateTimeField: UTCDateTimeField}


class ChannelInput(serializers.Serializer):
    channels = serializers.ListField(child=serializers.ChoiceField(choices=tuple(CHANNELS)), min_length=1, max_length=len(CHANNELS))
    fallback_to_english = serializers.BooleanField(default=False)

    def validate_channels(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Choose each channel once.")
        return value


class ScheduleInput(ChannelInput):
    scheduled_at = UTCDateTimeField(required=False, allow_null=True, default=None)
    cadence = serializers.ChoiceField(choices=tuple(CADENCES), default="ONCE")
    occurrence_count = serializers.IntegerField(min_value=1, max_value=MAX_OCCURRENCES, default=1)


class RescheduleInput(serializers.Serializer):
    scheduled_at = UTCDateTimeField()


class ApprovedCopyInput(serializers.Serializer):
    template_id = serializers.IntegerField(min_value=1)
    language = serializers.CharField(max_length=8)
    subject = serializers.CharField(max_length=200, allow_blank=True, default="")
    body = serializers.CharField(max_length=10000)


class ProbeInput(serializers.Serializer):
    channel = serializers.ChoiceField(choices=("EMAIL", "SMS"))
    destination = serializers.CharField(max_length=254)
    send = serializers.BooleanField(default=False)


class RunSerializer(DistributionSerializer):
    campaign_id = serializers.IntegerField(source="schedule.campaign_id")
    channels = serializers.JSONField(source="schedule.channels")
    approval_revision = UTCDateTimeField(source="schedule.approval_revision")

    class Meta:
        model = CampaignOccurrence
        fields = ["id", "schedule_id", "campaign_id", "ordinal", "channels", "approval_revision", "scheduled_at",
                  "status", "reason_code", "membership_resolved_at", "membership_count", "segment_id_snapshot", "finished_at"]


class ScheduleSerializer(DistributionSerializer):
    occurrences = RunSerializer(many=True)

    class Meta:
        model = CampaignSchedule
        fields = ["id", "campaign_id", "channels", "cadence", "approval_revision", "created_at", "created_by",
                  "cancelled_at", "fallback_to_english", "occurrences"]


class RunDetailSerializer(RunSerializer):
    delivery_totals = serializers.SerializerMethodField()
    schedule_cancellable = serializers.SerializerMethodField()
    retry_attempt_limit = serializers.IntegerField(default=MAX_ATTEMPTS, read_only=True)

    class Meta(RunSerializer.Meta):
        fields = [*RunSerializer.Meta.fields, "delivery_totals", "schedule_cancellable", "retry_attempt_limit"]

    def get_delivery_totals(self, obj) -> dict[str, int]:
        counts = obj.messages.order_by().values("status").annotate(count=Count("pk"))
        return {row["status"]: row["count"] for row in counts}

    def get_schedule_cancellable(self, obj) -> bool:
        return obj.schedule.cancelled_at is None and obj.schedule.occurrences.filter(status__in=OPEN_RUNS).exists()


class AttemptSerializer(DistributionSerializer):
    class Meta:
        model = CampaignDeliveryAttempt
        fields = ["number", "provider", "status", "reason_code", "provider_message_id", "reference", "started_at",
                  "finished_at", "reconcile_at", "lookup_count", "transient_failure"]

    def to_representation(self, instance):
        values = super().to_representation(instance)
        if not self.context.get("can_manage"):
            for field in ("provider_message_id", "reference"):
                values.pop(field)
        return values


class DeliverySerializer(DistributionSerializer):
    attempts = AttemptSerializer(many=True)
    retry_available = serializers.SerializerMethodField()

    class Meta:
        model = CampaignMessage
        fields = ["id", "occurrence_id", "recipient_id", "channel", "status", "reason_code", "preferred_language",
                  "selected_language", "selection", "template_snapshot_id", "sms_encoding", "sms_segments",
                  "attempt_count", "attempts", "created_at", "updated_at", "accepted_at", "delivered_at", "next_attempt_at",
                  "retry_available", "missing_placeholders"]

    def get_retry_available(self, obj) -> bool:
        if (not self.context.get("retry_open") or obj.status != DeliveryStatus.FAILED
                or not 0 < obj.attempt_count < MAX_ATTEMPTS):
            return False
        if not self.context.get("can_manage_all_channels") and obj.channel not in COMM_TEAM_CHANNELS:
            return False
        attempts = list(obj.attempts.all())
        return bool(attempts and attempts[-1].transient_failure)

    def to_representation(self, instance):
        values = super().to_representation(instance)
        if not self.context.get("can_manage"):
            values.pop("recipient_id")
        return values


class DeliveryFilter(serializers.Serializer):
    channel = serializers.ChoiceField(choices=tuple(CHANNELS), required=False)
    status = serializers.ChoiceField(choices=DeliveryStatus.choices, required=False)
    reason_code = serializers.CharField(max_length=64, required=False)
    selected_language = serializers.CharField(max_length=8, required=False)


COMM_TEAM_CHANNELS = {"EMAIL", "SMS"}


class CanDispatchCampaign(BasePermission):
    """Allow campaign managers/admins (all channels) or communication team (Email/SMS)."""

    message = "You do not have permission to dispatch or manage deliveries for this campaign."

    def has_permission(self, request, view) -> bool:
        return HasCampaignsManage().has_permission(request, view) or IsCommunicationTeamRole().has_permission(request, view)


class DistributionViewSet(viewsets.GenericViewSet):
    queryset = Campaign.objects.all()
    serializer_class = RunSerializer
    pagination_class = CampaignPagination

    def get_permissions(self):
        if self.action == "test_send":
            return [IsAdminRole()]
        if self.action in {"message_content", "mock_engagement_link", "revoke_engagement_link"}:
            return [HasCampaignsManage()]
        if self.action in {"create_schedule", "reschedule", "cancel_schedule", "retry", "update_approved_copy"}:
            return [CanDispatchCampaign()]
        return [HasCampaignsView()]

    def _require_allowed_channels(self, request, channels):
        if HasCampaignsManage().has_permission(request, self):
            return
        if not channels or not set(channels) <= COMM_TEAM_CHANNELS:
            raise PermissionDenied("Communication team members can only manage Email and SMS deliveries.")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "can_manage": HasCampaignsManage().has_permission(self.request, self)}

    def paged(self, rows, serializer, **context):
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(serializer(page, many=True, context={**self.get_serializer_context(), **context}).data)

    def run_queryset(self):
        return CampaignOccurrence.objects.filter(schedule__campaign_id=self.get_object().pk).select_related("schedule")

    @extend_schema(responses={200: dict})
    def engagement(self, request, pk=None, run_id=None):
        campaign = self.get_object()
        messages = CampaignMessage.objects.filter(occurrence__schedule__campaign=campaign)
        if run_id is not None:
            run = get_object_or_404(self.run_queryset(), pk=run_id)
            messages = messages.filter(occurrence=run)
        return private_response(engagement_summary(campaign, messages, run_id))

    @extend_schema(responses={200: dict})
    def mock_engagement_link(self, request, pk=None, run_id=None, message_id=None):
        run = get_object_or_404(self.run_queryset(), pk=run_id)
        return fixture_link(get_object_or_404(run.messages, pk=message_id))

    @extend_schema(request=None, responses={200: dict})
    def revoke_engagement_link(self, request, pk=None, run_id=None, message_id=None):
        run = get_object_or_404(self.run_queryset(), pk=run_id)
        message = get_object_or_404(run.messages, pk=message_id)
        revoked = EngagementLink.objects.filter(attempt__message=message, revoked_at__isnull=True).update(revoked_at=timezone.now())
        if revoked:
            distribution_audit(AuditAction.CAMPAIGN_ENGAGEMENT_REVOKE, pk, request, run_id=run_id, message_id=message_id)
        return private_response({"revoked": revoked})

    @extend_schema(request=ChannelInput, responses={200: dict})
    def reach(self, request, pk=None):
        serializer = ChannelInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        campaign = self.get_object()
        return Response(reach_estimate(campaign, **serializer.validated_data))

    @extend_schema(
        request=ScheduleInput, responses={201: ScheduleSerializer, 200: ScheduleSerializer},
        parameters=[OpenApiParameter("Idempotency-Key", str, OpenApiParameter.HEADER, required=True)],
    )
    def create_schedule(self, request, pk=None):
        serializer = ScheduleInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        self._require_allowed_channels(request, serializer.validated_data["channels"])
        schedule, created = create_schedule(pk, key=request.headers.get("Idempotency-Key"), request=request,
                                            **serializer.validated_data)
        return Response(ScheduleSerializer(schedule).data, status=201 if created else 200)

    @extend_schema(responses=ScheduleSerializer(many=True))
    def schedules(self, request, pk=None):
        rows = self.get_object().schedules.order_by("-pk").prefetch_related(
            Prefetch("occurrences", queryset=CampaignOccurrence.objects.order_by("ordinal")),
        )
        return self.paged(rows, ScheduleSerializer)

    @extend_schema(request=RescheduleInput, responses=ScheduleSerializer)
    def reschedule(self, request, pk=None, schedule_id=None):
        serializer = RescheduleInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        schedule = get_object_or_404(self.get_object().schedules, pk=schedule_id)
        self._require_allowed_channels(request, schedule.channels)
        schedule = reschedule(pk, schedule_id, serializer.validated_data["scheduled_at"], request)
        return Response(ScheduleSerializer(schedule).data)

    @extend_schema(request=None, responses=ScheduleSerializer)
    def cancel_schedule(self, request, pk=None, schedule_id=None):
        schedule = get_object_or_404(self.get_object().schedules, pk=schedule_id)
        self._require_allowed_channels(request, schedule.channels)
        return Response(ScheduleSerializer(cancel_schedule(pk, schedule_id, request)).data)

    @extend_schema(responses=RunSerializer(many=True))
    def runs(self, request, pk=None):
        return self.paged(self.run_queryset().order_by("-scheduled_at", "-pk"), RunSerializer)

    @extend_schema(responses=RunDetailSerializer)
    def run_detail(self, request, pk=None, run_id=None):
        return Response(RunDetailSerializer(get_object_or_404(self.run_queryset(), pk=run_id)).data)

    @extend_schema(parameters=[DeliveryFilter], responses=DeliverySerializer(many=True))
    def deliveries(self, request, pk=None, run_id=None):
        run = get_object_or_404(self.run_queryset(), pk=run_id)
        filters = DeliveryFilter(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = run.messages.filter(**filters.validated_data).order_by("pk").prefetch_related(
            Prefetch("attempts", queryset=CampaignDeliveryAttempt.objects.order_by("number")),
        )
        can_manage_all = HasCampaignsManage().has_permission(request, self)
        can_dispatch = CanDispatchCampaign().has_permission(request, self)
        retry_open = (
            can_dispatch and run.schedule.cancelled_at is None
            and run.status in {OccurrenceStatus.ACTIVE, OccurrenceStatus.COMPLETED}
            and same_approval(run.schedule.campaign, run.schedule)
            and not self.run_queryset().filter(status__in=OPEN_RUNS).exclude(schedule_id=run.schedule_id).exists()
        )
        return self.paged(rows, DeliverySerializer, retry_open=retry_open, can_manage_all_channels=can_manage_all)

    @extend_schema(request=None, responses={202: DeliverySerializer})
    def retry(self, request, pk=None, run_id=None, message_id=None):
        message_obj = get_object_or_404(
            CampaignMessage,
            pk=message_id,
            occurrence_id=run_id,
            occurrence__schedule__campaign_id=pk,
        )
        self._require_allowed_channels(request, [message_obj.channel])
        message = retry_message(pk, run_id, message_id, request)
        return Response(DeliverySerializer(message, context=self.get_serializer_context()).data, status=202)

    @extend_schema(responses={200: dict})
    def message_content(self, request, pk=None, run_id=None, message_id=None, attempt_number=None):
        run = get_object_or_404(self.run_queryset(), pk=run_id)
        message = get_object_or_404(run.messages, pk=message_id)
        attempt = message.attempts.filter(number=attempt_number).first() if attempt_number else message.attempts.order_by("-number").first()
        if attempt_number and not attempt:
            get_object_or_404(message.attempts, number=attempt_number)
        response = Response({"channel": message.channel, "outcome": attempt.status if attempt else message.status,
                             "attempt_number": attempt.number if attempt else None,
                             "provider": attempt.provider if attempt else None,
                             "mock_engagement_available": has_fixture_link(attempt),
                             "payload": attempt.submitted_payload if attempt else None})
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(responses={200: dict})
    def readiness(self, request, pk=None):
        self.get_object()
        return Response({
            channel: {**provider_readiness(channel), "engagement_link_enabled": bool(tracking_url(channel, "x" * TOKEN_LENGTH))}
            for channel in CHANNELS
        })

    @extend_schema(request=ProbeInput, responses={200: dict})
    def test_send(self, request, pk=None):
        self.get_object()
        serializer = ProbeInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        channel = data["channel"].lower()
        provider = configured_provider(channel)
        if provider not in SMOKE_PROVIDERS[channel]:
            provider = "disabled"
        status = 200
        try:
            result = run_probe(channel, data["destination"], send=data["send"], sms_mock_only=True)
        except SmokeError as error:
            reason = str(error).split(":", 1)[0]
            result = {"result": "failed", "reason_code": reason.upper()}
            status = 502 if reason.startswith("provider_") and reason != "provider_disabled" else 400
        distribution_audit(AuditAction.CAMPAIGN_DISTRIBUTION_TEST_SEND, pk, request, channel=data["channel"],
                           provider=provider, result=result["result"], dry_run=not data["send"])
        return Response({"provider": provider, "channel": data["channel"], **result}, status=status)

    @extend_schema(request=ApprovedCopyInput, responses={200: CampaignDetailSerializer})
    @transaction.atomic
    def update_approved_copy(self, request, pk=None):
        campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=pk)
        if campaign.status != CampaignStatus.APPROVED:
            raise Conflict("Only approved campaigns can edit the final delivery preview.")
        serializer = ApprovedCopyInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        link = campaign.linked_templates.select_related("template").filter(template_id=data["template_id"]).first()
        if link is None:
            raise ValidationError({"template_id": "Template is not linked to this campaign."})

        channel = link.channel_hint_snapshot or link.template.channel_hint
        if not HasCampaignsManage().has_permission(request, self) and channel not in (COMM_TEAM_CHANNELS | {"ANY"}):
            raise PermissionDenied("Communication team members can only edit Email and SMS copy.")

        subject = data["subject"]
        body = data["body"]
        problems = list(field_problems(channel, subject, body))
        if problems:
            errors = {}
            for field, message in problems:
                errors.setdefault(field, []).append(message)
            raise ValidationError(errors)

        language = data["language"]
        variants = dict(link.variant_snapshots or {})
        if not variants and link.snapshot_at:
            variants[link.language_id] = {"subject": link.subject_snapshot, "body": link.content_snapshot}
        if language != link.language_id and language not in variants:
            raise ValidationError({"language": "Choose an approved language of the included template."})

        variants[language] = {"subject": subject, "body": body}
        link.variant_snapshots = variants
        update_fields = ["variant_snapshots"]
        synced_template = False
        if language == link.language_id:
            link.subject_snapshot = subject
            link.content_snapshot = body
            update_fields.extend(["subject_snapshot", "content_snapshot"])
            template = link.template
            template.subject = subject
            template.content = body
            template.updated_by = request.user
            template.save(update_fields=["subject", "content", "updated_by", "updated_at"])
            synced_template = True
        if link.draft_variants:
            draft_variants = dict(link.draft_variants)
            if language in draft_variants:
                draft_variants[language] = {"subject": subject, "body": body}
                link.draft_variants = draft_variants
                update_fields.append("draft_variants")
        link.save(update_fields=update_fields)

        distribution_audit(
            AuditAction.CAMPAIGN_UPDATE,
            campaign.pk,
            request,
            template_id=link.template_id,
            language=language,
            synced_template=synced_template,
            final_preview_edit=True,
        )
        return Response(CampaignDetailSerializer(campaign, context={"request": request}).data)
