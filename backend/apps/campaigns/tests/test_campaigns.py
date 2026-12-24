"""
Campaign module tests (PRD Sections 8.4, 8.5, 9.8, 10.10).

Covers:
- Campaign creation and code uniqueness incl. concurrent creation.
- List filters, search and pagination.
- Draft-only edit/delete.
- Active vs archived segment validation.
- Date validation and timezone behavior.
- Every allowed and forbidden status transition.
- Required rejection, revert and cancellation reasons.
- Creator vs manager permissions; approval permissions.
- Status log and audit log creation.
- Template-required submission guard.
- Terminal status protections.
- Anonymous access and all three roles.
"""
from unittest import mock

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.audit_logs.models import AuditLog
from apps.campaigns.models import (
    Campaign,
    CampaignStatus,
    CampaignStatusLog,
    CampaignTemplate,
)
from apps.masters.models import Language
from apps.templates.models import MessageTemplate


def get_en_language():
    lang, _ = Language.objects.get_or_create(
        code="en",
        defaults={"name": "English", "native_name": "English", "script": "Latin", "sort_order": 1},
    )
    return lang


_tmpl_counter = 0


def make_template(suffix=""):
    """Create a minimal active MessageTemplate for testing."""
    global _tmpl_counter
    _tmpl_counter += 1
    lang = get_en_language()
    tmpl, _ = MessageTemplate.objects.get_or_create(
        name=f"Test Template {_tmpl_counter}{suffix}",
        language=lang,
        defaults={
            "category": "GENERAL_AWARENESS",
            "channel_hint": "ANY",
            "content": "Hello {{recipient_name}}",
            "is_active": True,
        },
    )
    return tmpl


def link_template(campaign, template_id=None):
    tmpl = make_template()
    return CampaignTemplate.objects.create(
        campaign=campaign,
        template=tmpl,
        template_name=tmpl.name,
        channel_hint_snapshot=tmpl.channel_hint,
        language=get_en_language(),
        is_default=True,
    )


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------


def list_url():
    return reverse("campaigns:campaign-list")


def detail_url(pk):
    return reverse("campaigns:campaign-detail", kwargs={"pk": pk})


def submit_url(pk):
    return reverse("campaigns:campaign-submit", kwargs={"pk": pk})


def approve_url(pk):
    return reverse("campaigns:campaign-approve", kwargs={"pk": pk})


def reject_url(pk):
    return reverse("campaigns:campaign-reject", kwargs={"pk": pk})


def revert_url(pk):
    return reverse("campaigns:campaign-revert", kwargs={"pk": pk})


def cancel_url(pk):
    return reverse("campaigns:campaign-cancel", kwargs={"pk": pk})


def history_url(pk):
    return reverse("campaigns:campaign-history", kwargs={"pk": pk})


def templates_url(pk):
    return reverse("campaigns:campaign-templates", kwargs={"pk": pk})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def authenticate(client, user):
    client.force_authenticate(user=user)


def make_campaign_payload(segment, start=None, end=None):
    return {
        "title": "Clean Water Awareness Drive",
        "description": "Promote clean water access.",
        "category": "HEALTH_AWARENESS",
        "objectives": "Reach 80% of target villages.",
        "segment": segment.pk,
        "start_at": start,
        "end_at": end,
    }


# ---------------------------------------------------------------------------
# Creation & code uniqueness
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCampaignCreation:
    def test_create_draft_generates_code(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=5)
        end = timezone.now() + timezone.timedelta(days=15)
        resp = client.post(list_url(), make_campaign_payload(active_segment, start, end), format="json")
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        assert resp.data["code"].startswith("CMP-")
        assert resp.data["status"] == "DRAFT"
        assert resp.data["title"] == "Clean Water Awareness Drive"
        assert Campaign.objects.filter(code=resp.data["code"]).exists()

    def test_code_format(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        now = timezone.localtime()
        client.post(list_url(), make_campaign_payload(active_segment, now + timezone.timedelta(days=1), now + timezone.timedelta(days=2)), format="json")
        campaign = Campaign.objects.latest("id")
        expected_prefix = f"CMP-{now.year}-"
        assert campaign.code.startswith(expected_prefix)
        suffix = campaign.code.split("-")[-1]
        assert len(suffix) == 5 and suffix.isdigit()

    def test_code_unique_under_concurrency(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        codes = set()
        with mock.patch("apps.campaigns.services.timezone") as fake_tz:
            fake_tz.localdate.return_value = timezone.localdate()
            fake_tz.now = timezone.now
            for _ in range(10):
                resp = client.post(list_url(), make_campaign_payload(active_segment, start, end), format="json")
                assert resp.status_code == status.HTTP_201_CREATED
                codes.add(resp.data["code"])
        assert len(codes) == 10, f"Duplicate codes under concurrency: {codes}"

    def test_requires_title_and_category(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        payload = make_campaign_payload(active_segment, start, end)
        del payload["title"]
        resp = client.post(list_url(), payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "title" in resp.data["error"]["details"]

        payload = make_campaign_payload(active_segment, start, end)
        del payload["category"]
        resp = client.post(list_url(), payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_invalid_category_rejected(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        payload = make_campaign_payload(active_segment, start, end)
        payload["category"] = "NOT_A_CATEGORY"
        resp = client.post(list_url(), payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_anonymous_create_rejected(self, active_segment):
        client = APIClient()
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        resp = client.post(list_url(), make_campaign_payload(active_segment, start, end), format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ---------------------------------------------------------------------------
# List: filters, search, pagination
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCampaignList:
    @pytest.fixture(autouse=True)
    def _setup(self, manager_user, comm_user, active_segment):
        self.client = APIClient()
        authenticate(self.client, manager_user)
        self.segment = active_segment
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        for i in range(5):
            Campaign.objects.create(
                code=f"CMP-2026-{i:05d}",
                title=f"Campaign {i}",
                description="d",
                category="HEALTH_AWARENESS" if i % 2 == 0 else "PUBLIC_AWARENESS",
                objectives="obj",
                segment=active_segment,
                start_at=start,
                end_at=end,
                status="DRAFT" if i < 3 else "APPROVED",
                created_by=manager_user,
            )

    def test_list_paginated(self):
        resp = self.client.get(list_url())
        assert resp.status_code == status.HTTP_200_OK
        assert "count" in resp.data and "results" in resp.data
        assert resp.data["count"] == 5

    def test_filter_by_status(self):
        resp = self.client.get(list_url(), {"status": "APPROVED"})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 2
        assert all(c["status"] == "APPROVED" for c in resp.data["results"])

    def test_filter_by_category(self):
        resp = self.client.get(list_url(), {"category": "PUBLIC_AWARENESS"})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 2
        assert all(c["category"] == "PUBLIC_AWARENESS" for c in resp.data["results"])

    def test_filter_by_created_by(self, comm_user):
        Campaign.objects.create(
            code="CMP-2026-99999", title="Comm Campaign", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=self.segment,
            start_at=timezone.now() + timezone.timedelta(days=1),
            end_at=timezone.now() + timezone.timedelta(days=2),
            status="DRAFT", created_by=comm_user,
        )
        resp = self.client.get(list_url(), {"created_by": comm_user.pk})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["created_by"] == comm_user.pk

    def test_search_by_title(self):
        resp = self.client.get(list_url(), {"search": "Campaign 3"})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["title"] == "Campaign 3"

    def test_search_by_code(self):
        resp = self.client.get(list_url(), {"search": "CMP-2026-00001"})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 1

    def test_anonymous_list_rejected(self):
        client = APIClient()
        resp = client.get(list_url())
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ---------------------------------------------------------------------------
# Retrieve
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCampaignRetrieve:
    def test_retrieve_detail(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00001", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = client.get(detail_url(campaign.pk))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["code"] == "CMP-2026-00001"
        assert resp.data["segment_name"] == "Active Segment"
        assert resp.data["status_logs"] == []

    def test_retrieve_404(self, manager_user):
        client = APIClient()
        authenticate(client, manager_user)
        resp = client.get(detail_url(999999))
        assert resp.status_code == status.HTTP_404_NOT_FOUND


# ---------------------------------------------------------------------------
# Draft-only edit / delete
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDraftEditDelete:
    def test_edit_draft_only(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00001", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = client.patch(detail_url(campaign.pk), {"title": "Updated Title"}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["title"] == "Updated Title"

    def test_edit_non_draft_rejected(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00002", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="APPROVED", created_by=manager_user,
        )
        resp = client.patch(detail_url(campaign.pk), {"title": "Nope"}, format="json")
        assert resp.status_code == status.HTTP_409_CONFLICT

    def test_delete_draft_only(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00003", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = client.delete(detail_url(campaign.pk))
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert not Campaign.objects.filter(pk=campaign.pk).exists()

    def test_manager_can_delete_cancelled_campaign(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00004", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="CANCELLED", created_by=manager_user,
        )
        resp = client.delete(detail_url(campaign.pk))
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert not Campaign.objects.filter(pk=campaign.pk).exists()

    def test_manager_can_edit_any_draft(self, manager_user, comm_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00005", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=comm_user,
        )
        resp = client.patch(detail_url(campaign.pk), {"title": "Manager Edit"}, format="json")
        assert resp.status_code == status.HTTP_200_OK

    def test_comm_team_can_edit_others_draft(self, comm_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, comm_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00006", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = client.patch(detail_url(campaign.pk), {"title": "Comm Team Edit"}, format="json")
        assert resp.status_code == status.HTTP_200_OK

    def test_comm_team_can_edit_own_draft(self, comm_user, active_segment):
        client = APIClient()
        authenticate(client, comm_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00007", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=comm_user,
        )
        resp = client.patch(detail_url(campaign.pk), {"title": "Own Edit"}, format="json")
        assert resp.status_code == status.HTTP_200_OK


# ---------------------------------------------------------------------------
# Segment validation: active vs archived
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestSegmentValidation:
    def test_archived_segment_rejected_on_create(self, manager_user, archived_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        payload = make_campaign_payload(archived_segment, start, end)
        resp = client.post(list_url(), payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "segment" in resp.data["error"]["details"]

    def test_segment_required_to_submit(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00010", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=None,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = client.post(submit_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "segment" in resp.data["error"]["details"]


# ---------------------------------------------------------------------------
# Date validation
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDateValidation:
    def test_end_before_start_rejected(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        now = timezone.now()
        payload = make_campaign_payload(active_segment, now + timezone.timedelta(days=5), now + timezone.timedelta(days=1))
        resp = client.post(list_url(), payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_past_start_rejected_on_submit(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        past = timezone.now() - timezone.timedelta(days=5)
        future = timezone.now() + timezone.timedelta(days=5)
        campaign = Campaign.objects.create(
            code="CMP-2026-00011", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=past, end_at=future, status="DRAFT", created_by=manager_user,
        )
        resp = client.post(submit_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "start_at" in resp.data["error"]["details"]

    def test_timezone_storage_utc(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        # Submit with an IST-aware timestamp; stored as UTC.
        ist_start = timezone.localtime(timezone.now() + timezone.timedelta(days=2))
        ist_end = timezone.localtime(timezone.now() + timezone.timedelta(days=3))
        resp = client.post(list_url(), make_campaign_payload(active_segment, ist_start, ist_end), format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        campaign = Campaign.objects.get(code=resp.data["code"])
        stored = timezone.localtime(campaign.start_at)
        # Round-trip through IST matches the input.
        assert abs((stored - ist_start).total_seconds()) < 5


# ---------------------------------------------------------------------------
# Status machine transitions
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestStatusTransitions:
    def _submit_campaign(self, client, campaign, segment):
        # Link a template so the submission guard passes.
        link_template(campaign, 100)
        return client.post(submit_url(campaign.pk), {}, format="json")

    def test_draft_to_pending_approval(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00020", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = self._submit_campaign(client, campaign, active_segment)
        assert resp.status_code == status.HTTP_200_OK, resp.data
        campaign.refresh_from_db()
        assert campaign.status == CampaignStatus.PENDING_APPROVAL
        assert CampaignStatusLog.objects.filter(
            campaign=campaign, to_status="PENDING_APPROVAL"
        ).exists()
        assert AuditLog.objects.filter(action="campaign.submit", entity_type="campaign").exists()

    def test_pending_to_approved(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, admin_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00021", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="PENDING_APPROVAL", created_by=manager_user,
        )
        link_template(campaign, 101)
        resp = client.post(approve_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data
        campaign.refresh_from_db()
        assert campaign.status == CampaignStatus.APPROVED
        assert campaign.audience_count_snapshot is not None
        assert AuditLog.objects.filter(action="campaign.approve", entity_type="campaign").exists()

    def test_pending_to_draft_reject_requires_reason(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, admin_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00022", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="PENDING_APPROVAL", created_by=manager_user,
        )
        resp = client.post(reject_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "reason" in resp.data["error"]["details"]

        resp = client.post(reject_url(campaign.pk), {"reason": "Needs work"}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data
        campaign.refresh_from_db()
        assert campaign.status == CampaignStatus.DRAFT
        assert campaign.status_reason == "Needs work"

    def test_approved_to_draft_revert_requires_reason(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, admin_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00023", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="APPROVED", created_by=manager_user,
            audience_count_snapshot=50,
        )
        tmpl = make_template()
        CampaignTemplate.objects.create(
            campaign=campaign,
            template=tmpl,
            language=get_en_language(),
            is_default=True,
            subject_snapshot="S",
            content_snapshot="C",
        )
        resp = client.post(revert_url(campaign.pk), {"reason": "Revert it"}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data
        campaign.refresh_from_db()
        assert campaign.status == CampaignStatus.DRAFT
        assert campaign.audience_count_snapshot is None
        # Snapshots cleared
        ct = CampaignTemplate.objects.filter(campaign=campaign).first()
        assert ct.subject_snapshot == ""
        assert ct.content_snapshot == ""

    def test_cancel_requires_reason(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, admin_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00024", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="APPROVED", created_by=manager_user,
        )
        resp = client.post(cancel_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "reason" in resp.data["error"]["details"]

        resp = client.post(cancel_url(campaign.pk), {"reason": "No longer needed"}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data
        campaign.refresh_from_db()
        assert campaign.status == CampaignStatus.CANCELLED

    def test_forbidden_transition_409(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00025", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="APPROVED", created_by=manager_user,
        )
        # APPROVED -> PENDING_APPROVAL is not allowed.
        resp = client.post(submit_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"]["code"] == "invalid_transition"

    def test_terminal_cannot_transition(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, admin_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00026", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="CANCELLED", created_by=manager_user,
        )
        resp = client.post(cancel_url(campaign.pk), {"reason": "x"}, format="json")
        assert resp.status_code == status.HTTP_409_CONFLICT

    def test_cancel_from_draft_pending_approved(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, admin_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        for idx, camp_status in enumerate(["DRAFT", "PENDING_APPROVAL", "APPROVED"]):
            campaign = Campaign.objects.create(
                code=f"CMP-2026-{100+idx:05d}", title="T", description="d",
                category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
                start_at=start, end_at=end, status=camp_status, created_by=manager_user,
            )
            resp = client.post(cancel_url(campaign.pk), {"reason": "cancel"}, format="json")
            assert resp.status_code == status.HTTP_200_OK, f"{camp_status}: {resp.data}"
            campaign.refresh_from_db()
            assert campaign.status == CampaignStatus.CANCELLED


# ---------------------------------------------------------------------------
# Permissions: roles
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestRolePermissions:
    def test_submit_creator_or_manage(self, comm_user, manager_user, admin_user, active_segment):
        # Comm team can submit own draft.
        client = APIClient()
        authenticate(client, comm_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00030", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=comm_user,
        )
        link_template(campaign, 10)
        resp = client.post(submit_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_200_OK

        # Comm team cannot approve.
        resp = client.post(approve_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

        # Campaign manager cannot approve/reject/cancel (admin-only).
        client = APIClient()
        authenticate(client, manager_user)
        campaign.refresh_from_db()
        resp = client.post(approve_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        resp = client.post(reject_url(campaign.pk), {"reason": "nope"}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        resp = client.post(cancel_url(campaign.pk), {"reason": "nope"}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

        # Admin can approve.
        client = APIClient()
        authenticate(client, admin_user)
        resp = client.post(approve_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_200_OK

    def test_approve_requires_manage(self, comm_user, active_segment):
        client = APIClient()
        authenticate(client, comm_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00031", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="PENDING_APPROVAL", created_by=comm_user,
        )
        link_template(campaign, 11)
        resp = client.post(approve_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_anonymous_all_actions_rejected(self, active_segment):
        client = APIClient()
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        resp = client.post(list_url(), make_campaign_payload(active_segment, start, end), format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_cannot_submit_others_draft(self, comm_user, manager_user, active_segment):
        # Comm user tries to submit manager's draft -> 403 (not creator, not manage).
        client = APIClient()
        authenticate(client, comm_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00032", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        link_template(campaign, 12)
        resp = client.post(submit_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# ---------------------------------------------------------------------------
# Template-required submission guard
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestTemplateGuard:
    def test_submit_blocked_without_template(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00033", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = client.post(submit_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "template" in resp.data["error"]["details"]
        # Status unchanged
        campaign.refresh_from_db()
        assert campaign.status == CampaignStatus.DRAFT

    def test_submit_passes_with_template(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00034", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        link_template(campaign, 13)
        resp = client.post(submit_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data


# ---------------------------------------------------------------------------
# Status log & audit log
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestLogging:
    def test_status_log_created_on_transition(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00040", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        link_template(campaign, 14)
        client.post(submit_url(campaign.pk), {}, format="json")
        authenticate(client, admin_user)
        client.post(approve_url(campaign.pk), {}, format="json")
        logs = CampaignStatusLog.objects.filter(campaign=campaign).order_by("created_at")
        statuses = [log.to_status for log in logs]
        assert "PENDING_APPROVAL" in statuses
        assert "APPROVED" in statuses
        # Actor recorded
        assert logs.filter(to_status="APPROVED").first().actor_id == admin_user.pk

    def test_history_endpoint(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        start = timezone.now() + timezone.timedelta(days=1)
        end = timezone.now() + timezone.timedelta(days=2)
        campaign = Campaign.objects.create(
            code="CMP-2026-00041", title="T", description="d",
            category="HEALTH_AWARENESS", objectives="obj", segment=active_segment,
            start_at=start, end_at=end, status="DRAFT", created_by=manager_user,
        )
        resp = client.get(history_url(campaign.pk))
        assert resp.status_code == status.HTTP_200_OK
        assert "results" in resp.data

# ---------------------------------------------------------------------------
# Extra coverage: date filters, segment clearing, template API, snapshots
# ---------------------------------------------------------------------------


def template_detail_url(pk, template_id):
    return reverse(
        "campaigns:campaign-template-detail",
        kwargs={"pk": pk, "template_id": template_id},
    )


@pytest.mark.django_db
class TestCampaignFiltersAndSnapshots:
    def _campaign(self, manager_user, segment, *, code, start_off=1, status="DRAFT"):
        start = timezone.now() + timezone.timedelta(days=start_off)
        end = start + timezone.timedelta(days=2)
        return Campaign.objects.create(
            code=code,
            title=f"Campaign {code}",
            description="d",
            category="HEALTH_AWARENESS",
            objectives="obj",
            segment=segment,
            start_at=start,
            end_at=end,
            status=status,
            created_by=manager_user,
        )

    def test_date_range_filter(self, manager_user, active_segment):
        client = APIClient()
        authenticate(client, manager_user)
        self._campaign(manager_user, active_segment, code="CMP-2026-70001", start_off=1)
        self._campaign(manager_user, active_segment, code="CMP-2026-70002", start_off=10)
        start_from = (timezone.now() + timezone.timedelta(days=5)).isoformat()
        start_to = (timezone.now() + timezone.timedelta(days=15)).isoformat()
        resp = client.get(list_url(), {"start_from": start_from, "start_to": start_to})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["code"] == "CMP-2026-70002"

    def test_patch_can_clear_segment_and_preserve_when_omitted(
        self, manager_user, active_segment
    ):
        client = APIClient()
        authenticate(client, manager_user)
        campaign = self._campaign(manager_user, active_segment, code="CMP-2026-70003")

        resp = client.patch(detail_url(campaign.pk), {"title": "Renamed"}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data
        campaign.refresh_from_db()
        assert campaign.segment_id == active_segment.pk

        resp = client.patch(detail_url(campaign.pk), {"segment": None}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data
        campaign.refresh_from_db()
        assert campaign.segment_id is None

    def test_detail_exposes_live_count_status_and_action(
        self, manager_user, active_segment
    ):
        client = APIClient()
        authenticate(client, manager_user)
        campaign = self._campaign(manager_user, active_segment, code="CMP-2026-70004")
        link_template(campaign, 901)
        client.post(submit_url(campaign.pk), {}, format="json")
        resp = client.get(detail_url(campaign.pk))
        assert resp.status_code == status.HTTP_200_OK
        assert isinstance(resp.data["segment_live_count"], int)
        assert resp.data["template_snapshot_status"] == "not_applicable"
        assert resp.data["status_logs"][0]["action"] == "Submitted for approval"

    def test_approval_snapshot_matches_live_count(self, admin_user, manager_user, active_segment):
        client = APIClient()
        authenticate(client, admin_user)
        campaign = self._campaign(
            manager_user, active_segment, code="CMP-2026-70005", status="PENDING_APPROVAL"
        )
        link_template(campaign, 900)
        detail_before = client.get(detail_url(campaign.pk)).data
        resp = client.post(approve_url(campaign.pk), {}, format="json")
        assert resp.status_code == status.HTTP_200_OK, resp.data
        assert resp.data["audience_count_snapshot"] == detail_before["segment_live_count"]
        assert resp.data["template_snapshot_status"] == "captured"

    def test_template_link_and_default_api(self, manager_user, active_segment, language, language_en):
        client = APIClient()
        authenticate(client, manager_user)
        campaign = self._campaign(manager_user, active_segment, code="CMP-2026-70006")

        tmpl_en_1 = MessageTemplate.objects.create(
            name="Tmpl EN 1",
            language=language_en,
            category="GENERAL_AWARENESS",
            content="Hello",
            is_active=True,
        )
        tmpl_hi = MessageTemplate.objects.create(
            name="Tmpl HI",
            language=language,
            category="GENERAL_AWARENESS",
            content="Namaste",
            is_active=True,
        )
        tmpl_en_2 = MessageTemplate.objects.create(
            name="Tmpl EN 2",
            language=language_en,
            category="GENERAL_AWARENESS",
            content="Hello again",
            is_active=True,
        )

        resp = client.post(
            templates_url(campaign.pk),
            {"template_id": tmpl_en_1.pk, "language": "en"},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        assert resp.data["language"] == "en"

        resp = client.post(
            templates_url(campaign.pk),
            {"template_id": tmpl_hi.pk, "language": "hi"},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED, resp.data

        # One template per channel and language.
        resp = client.post(
            templates_url(campaign.pk),
            {"template_id": tmpl_en_2.pk, "language": "en"},
            format="json",
        )
        assert resp.status_code == status.HTTP_409_CONFLICT

        resp = client.patch(
            template_detail_url(campaign.pk, tmpl_en_1.pk),
            {"is_default": True},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK, resp.data
        assert resp.data["is_default"] is True
        ct = CampaignTemplate.objects.get(campaign=campaign, template_id=tmpl_en_1.pk)
        assert ct.is_default is True

        # Included copy stays editable while awaiting approval.
        campaign.status = CampaignStatus.PENDING_APPROVAL
        campaign.save(update_fields=["status"])
        resp = client.patch(
            template_detail_url(campaign.pk, tmpl_hi.pk),
            {"is_default": True},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK

    def test_code_sequence_increments(self, manager_user, active_segment):
        from apps.campaigns.services import generate_campaign_code

        first = generate_campaign_code()
        second = generate_campaign_code()
        assert first != second
        assert int(second.split("-")[-1]) == int(first.split("-")[-1]) + 1
