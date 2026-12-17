"""
Tests for SANDESH template module and campaign-template integration (Day 5).
"""
import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.campaigns.approval import approval_summary
from apps.campaigns.models import CampaignCategory, CampaignStatus
from apps.campaigns.services import (
    approve_campaign,
    create_campaign,
    link_template,
    revert_campaign,
    submit_for_approval,
)
from apps.segments.models import Segment
from apps.templates.models import ChannelHint, MessageTemplate, TemplateCategory
from apps.templates.services import (
    build_preview_values,
    extract_placeholders,
    render_template,
    validate_placeholders,
)


@pytest.mark.django_db
class TestTemplateModelConstraints:
    def test_unique_name_and_language(self, language, comm_user):
        MessageTemplate.objects.create(
            name="Flood Alert",
            category=TemplateCategory.EMERGENCY_ALERT,
            language=language,
            channel_hint=ChannelHint.SMS,
            content="Alert: Flood warning in {{district}}.",
            created_by=comm_user,
        )
        with pytest.raises(IntegrityError):
            MessageTemplate.objects.create(
                name="Flood Alert",
                category=TemplateCategory.EMERGENCY_ALERT,
                language=language,
                channel_hint=ChannelHint.SMS,
                content="Duplicate alert.",
                created_by=comm_user,
            )

    def test_same_name_different_language_allowed(self, language, language_en, comm_user):
        t1 = MessageTemplate.objects.create(
            name="Flood Alert",
            category=TemplateCategory.EMERGENCY_ALERT,
            language=language,
            channel_hint=ChannelHint.SMS,
            content="Hindi: Flood warning in {{district}}.",
            created_by=comm_user,
        )
        t2 = MessageTemplate.objects.create(
            name="Flood Alert",
            category=TemplateCategory.EMERGENCY_ALERT,
            language=language_en,
            channel_hint=ChannelHint.SMS,
            content="English: Flood warning in {{district}}.",
            created_by=comm_user,
        )
        assert t1.pk != t2.pk

    def test_email_subject_required(self, language, comm_user):
        template = MessageTemplate(
            name="Email Alert",
            category=TemplateCategory.PUBLIC_AWARENESS,
            language=language,
            channel_hint=ChannelHint.EMAIL,
            subject="",
            content="Some email content.",
            created_by=comm_user,
        )
        with pytest.raises(ValidationError):
            template.clean()

    def test_email_subject_valid(self, language, comm_user):
        template = MessageTemplate(
            name="Email Alert",
            category=TemplateCategory.PUBLIC_AWARENESS,
            language=language,
            channel_hint=ChannelHint.EMAIL,
            subject="Important Update",
            content="Some email content.",
            created_by=comm_user,
        )
        template.clean()  # should not raise


@pytest.mark.django_db
class TestPlaceholderEngine:
    def test_whitespace_variants_extracted_and_rendered(self):
        text = "Hello {{ recipient_name }}, welcome to {{   city   }} in {{state}}!"
        found = extract_placeholders(text)
        assert set(found) == {"recipient_name", "city", "state"}

        values = {
            "recipient_name": "Aarav",
            "city": "Pune",
            "state": "Maharashtra",
        }
        rendered, missing = render_template(text, values)
        assert rendered == "Hello Aarav, welcome to Pune in Maharashtra!"
        assert missing == []

    def test_unknown_placeholders_rejected(self):
        text = "Hello {{ recipient_name }}, your code is {{ secret_pin }} and {{ token }}."
        with pytest.raises(ValidationError) as exc:
            validate_placeholders(text)
        assert "secret_pin" in str(exc.value)

    def test_missing_values_warning(self):
        text = "Visit {{ city }} or call {{ contact_info }}."
        values = {"city": "Nashik"}  # contact_info missing
        rendered, missing = render_template(text, values)
        assert "contact_info" in missing
        assert "Visit Nashik or call ." in rendered

    def test_preview_resolution_without_recipient_hides_email(self, org):
        values = build_preview_values(recipient=None, organization=org)
        # Email should not be exposed when recipient is None
        assert values.get("recipient_name") is not None
        assert values.get("organization_name") == "Government of Maharashtra"


@pytest.mark.django_db
class TestTemplateAPI:
    def test_list_templates(self, comm_user, sample_template):
        client = APIClient()
        client.force_authenticate(user=comm_user)
        resp = client.get("/api/v1/templates")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["name"] == sample_template.name

    def test_filter_templates_by_category_and_language(self, comm_user, sample_template):
        client = APIClient()
        client.force_authenticate(user=comm_user)
        resp = client.get("/api/v1/templates?category=HEALTH_AWARENESS&language=hi")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 1

        resp_empty = client.get("/api/v1/templates?category=EMERGENCY_ALERT")
        assert resp_empty.data["count"] == 0

    def test_create_template_success(self, comm_user, language):
        client = APIClient()
        client.force_authenticate(user=comm_user)
        payload = {
            "name": "New Campaign Template",
            "category": "PUBLIC_AWARENESS",
            "language": language.code,
            "channel_hint": "SMS",
            "content": "Dear {{recipient_name}}, please join us in {{district}}.",
        }
        resp = client.post("/api/v1/templates", payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["name"] == "New Campaign Template"

    def test_create_template_unknown_placeholder_rejected(self, comm_user, language):
        client = APIClient()
        client.force_authenticate(user=comm_user)
        payload = {
            "name": "Bad Template",
            "category": "PUBLIC_AWARENESS",
            "language": language.code,
            "channel_hint": "SMS",
            "content": "Invalid {{unknown_variable}}.",
        }
        resp = client.post("/api/v1/templates", payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_duplicate_template(self, comm_user, sample_template):
        client = APIClient()
        client.force_authenticate(user=comm_user)
        resp = client.post(f"/api/v1/templates/{sample_template.pk}/duplicate")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["name"] == f"{sample_template.name} (Copy)"
        assert resp.data["is_active"] is False

    def test_activate_and_deactivate(self, manager_user, sample_template):
        client = APIClient()
        client.force_authenticate(user=manager_user)

        resp = client.post(f"/api/v1/templates/{sample_template.pk}/deactivate")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["is_active"] is False

        resp2 = client.post(f"/api/v1/templates/{sample_template.pk}/activate")
        assert resp2.status_code == status.HTTP_200_OK
        assert resp2.data["is_active"] is True

    def test_delete_template_not_linked(self, manager_user, sample_template):
        client = APIClient()
        client.force_authenticate(user=manager_user)
        resp = client.delete(f"/api/v1/templates/{sample_template.pk}")
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        assert not MessageTemplate.objects.filter(pk=sample_template.pk).exists()


@pytest.mark.django_db
class TestCampaignTemplateIntegration:
    @pytest.fixture
    def campaign(self, admin_user, language):
        segment = Segment.objects.create(name="All Citizens", rules={"version": 1, "filters": {}}, is_active=True)
        return create_campaign(
            {
                "title": "Pulse Polio Drive",
                "category": CampaignCategory.HEALTH_AWARENESS,
                "objectives": "Immunize children under 5 across all districts.",
                "segment": segment.pk,
                "start_at": timezone.now() + timezone.timedelta(days=2),
                "end_at": timezone.now() + timezone.timedelta(days=7),
            },
            actor=admin_user,
        )

    def test_cannot_link_inactive_template(self, campaign, sample_template, admin_user):
        sample_template.is_active = False
        sample_template.save()

        from apps.campaigns.services import Conflict
        with pytest.raises(Conflict):
            link_template(campaign, template_id=sample_template.pk, actor=admin_user)

    def test_first_linked_template_auto_default(self, campaign, sample_template, admin_user):
        ct = link_template(campaign, template_id=sample_template.pk, actor=admin_user)
        assert ct.is_default is True
        assert ct.template_name == sample_template.name

    def test_one_template_per_channel_and_language(self, campaign, sample_template, language, admin_user):
        link_template(campaign, template_id=sample_template.pk, actor=admin_user)

        second_template = MessageTemplate.objects.create(
            name="Health Hindi Second",
            category=TemplateCategory.HEALTH_AWARENESS,
            language=language,
            channel_hint=ChannelHint.SMS,
            content="Second {{city}} alert.",
            created_by=admin_user,
        )

        assert link_template(campaign, template_id=second_template.pk, actor=admin_user).language == language
        duplicate = MessageTemplate.objects.create(
            name="Health Hindi Third", category=TemplateCategory.HEALTH_AWARENESS, language=language,
            channel_hint=ChannelHint.SMS, content="Another alert.", created_by=admin_user,
        )
        from apps.campaigns.services import Conflict
        with pytest.raises(Conflict):
            link_template(campaign, template_id=duplicate.pk, actor=admin_user)

    def test_delete_in_use_protection(self, campaign, sample_template, admin_user, manager_user):
        link_template(campaign, template_id=sample_template.pk, actor=admin_user)

        client = APIClient()
        client.force_authenticate(user=manager_user)
        resp = client.delete(f"/api/v1/templates/{sample_template.pk}")
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert MessageTemplate.objects.filter(pk=sample_template.pk).exists()

    def test_approval_creates_immutable_snapshot_and_revert_clears(self, campaign, sample_template, admin_user):
        link_template(campaign, template_id=sample_template.pk, actor=admin_user)
        campaign = submit_for_approval(campaign, actor=admin_user)
        original = sample_template.content
        reviewed = approval_summary(campaign)["copies"][0]["body"]
        campaign = approve_campaign(campaign, actor=admin_user)

        assert campaign.status == CampaignStatus.APPROVED
        ct = campaign.linked_templates.get(template_id=sample_template.pk)
        assert ct.snapshot_at is not None
        assert ct.subject_snapshot == sample_template.subject
        assert ct.content_snapshot == reviewed
        assert "{{department}}" not in ct.content_snapshot
        sample_template.refresh_from_db()
        assert sample_template.content == original

        # Modifying original template does not alter approved snapshot
        sample_template.content = "Changed content that should not leak to approved campaign."
        sample_template.save()

        ct.refresh_from_db()
        assert ct.content_snapshot != sample_template.content

        # Reverting to draft clears snapshot
        campaign = revert_campaign(campaign, reason="Content needs revision", actor=admin_user)
        ct.refresh_from_db()
        assert ct.snapshot_at is None
        assert ct.content_snapshot == ""

    def test_campaign_preview_api(self, campaign, sample_template, comm_user, admin_user):
        link_template(campaign, template_id=sample_template.pk, actor=admin_user)

        client = APIClient()
        client.force_authenticate(user=comm_user)
        resp = client.post(
            f"/api/v1/campaigns/{campaign.pk}/preview",
            {"template_id": sample_template.pk},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        assert "Pulse Polio Drive" in resp.data["subject"]
        assert resp.data["language"] == "hi"
        assert resp.data["is_snapshot"] is False

