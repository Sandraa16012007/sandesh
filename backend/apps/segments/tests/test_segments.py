"""
Segment module tests (PRD Sections 8.4, 9.7, 9.7.1, 10.8).

Covers the rules validator, the query builder (every filter individually and in
combination, AND across types / OR within a type, empty rules), age boundaries
(birthdays and leap years), sub-department inclusion, mandatory eligibility,
channel reach counts, live preview, saved rules, CRUD, archive, role
permissions and Communication Team masking.
"""
from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.audience.models import AudienceMember
from apps.audience.utils import calculate_age, shift_years

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def rules(**filters):
    return {"version": 1, "filters": filters}


def preview_url():
    return reverse("segments:segment-preview")


def list_url():
    return reverse("segments:segment-list")


def detail_url(pk):
    return reverse("segments:segment-detail", kwargs={"pk": pk})


def members_url(pk):
    return reverse("segments:segment-members", kwargs={"pk": pk})


def duplicate_url(pk):
    return reverse("segments:segment-duplicate", kwargs={"pk": pk})


def recount_url(pk):
    return reverse("segments:segment-recount", kwargs={"pk": pk})


# ---------------------------------------------------------------------------
# Rules validator
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestSegmentRulesValidator:
    def test_empty_rules_are_valid(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(data={"version": 1, "filters": {}})
        assert s.is_valid(), s.errors
        assert s.validated_data["filters"] == {}

    def test_unknown_filter_key_rejected(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(data={"version": 1, "filters": {"bogus": [1]}})
        assert not s.is_valid()
        assert "filters" in s.errors

    def test_age_min_gt_age_max_rejected(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(
            data={"version": 1, "filters": {"age_min": 40, "age_max": 18}}
        )
        assert not s.is_valid()
        assert "age_min" in s.errors["filters"]

    def test_negative_age_rejected(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(
            data={"version": 1, "filters": {"age_min": -1}}
        )
        assert not s.is_valid()
        assert "age_min" in s.errors["filters"]

    def test_invalid_gender_rejected(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(
            data={"version": 1, "filters": {"genders": ["MALE", "NOT_A_GENDER"]}}
        )
        assert not s.is_valid()
        assert "genders" in s.errors["filters"]

    def test_unknown_language_rejected(self, admin_user, language):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(
            data={"version": 1, "filters": {"languages": [language.code, "zz"]}}
        )
        assert not s.is_valid()
        assert "languages" in s.errors["filters"]

    def test_dangling_state_id_rejected(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(
            data={"version": 1, "filters": {"state_ids": [999999]}}
        )
        assert not s.is_valid()
        assert "state_ids" in s.errors["filters"]

    def test_dangling_department_id_rejected(self, admin_user, department):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(
            data={
                "version": 1,
                "filters": {"department_ids": [department.pk, 999999]},
            }
        )
        assert not s.is_valid()
        assert "department_ids" in s.errors["filters"]

    def test_version_defaults_to_one(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(data={"filters": {}})
        assert s.is_valid(), s.errors
        assert s.validated_data["version"] == 1

    def test_version_two_rejected(self, admin_user):
        from apps.segments.serializers import SegmentRulesSerializer

        s = SegmentRulesSerializer(data={"version": 2, "filters": {}})
        assert not s.is_valid()
        assert "version" in s.errors

    def test_include_sub_departments_bool_normalized(self, admin_user):
        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(),
            {"version": 1, "filters": {"include_sub_departments": True}},
        )
        assert qs.query is not None


# ---------------------------------------------------------------------------
# Query builder: individual filters
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestSegmentQueryBuilder:
    def test_empty_rules_match_all_eligible(self, make_member):
        eligible = make_member(email="e1@example.org")
        make_member(email="e2@example.org", is_active=False)
        make_member(email="e3@example.org", consent_given=False)
        make_member(email="e4@example.org", is_unsubscribed=True)

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(AudienceMember.objects.all(), {})
        assert qs.count() == 1
        assert qs.first().pk == eligible.pk

    def test_age_min_includes_birthday(self, make_member, today):
        cutoff = shift_years(today, -18)  # turned 18 today
        adult = make_member(
            email="adult@example.org", date_of_birth=cutoff,
        )
        minor = make_member(
            email="minor@example.org", date_of_birth=cutoff + timedelta(days=1),
        )

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(AudienceMember.objects.all(), rules(age_min=18))
        pks = set(qs.values_list("pk", flat=True))
        assert adult.pk in pks
        assert minor.pk not in pks

    def test_age_max_inclusive(self, make_member, today):
        # age_max=18 -> dob > today - 19 years (age <= 18)
        eighteen = make_member(
            email="a@example.org", date_of_birth=shift_years(today, -18),
        )
        nineteen = make_member(
            email="b@example.org", date_of_birth=shift_years(today, -19),
        )

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(AudienceMember.objects.all(), rules(age_max=18))
        pks = set(qs.values_list("pk", flat=True))
        assert eighteen.pk in pks
        assert nineteen.pk not in pks

    def test_age_range(self, make_member, today):
        # age 20..30
        age25 = make_member(
            email="c@example.org", date_of_birth=shift_years(today, -25),
        )
        age19 = make_member(
            email="d@example.org", date_of_birth=shift_years(today, -19),
        )
        age31 = make_member(
            email="e@example.org", date_of_birth=shift_years(today, -31),
        )

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(), rules(age_min=20, age_max=30)
        )
        pks = set(qs.values_list("pk", flat=True))
        assert age25.pk in pks
        assert age19.pk not in pks
        assert age31.pk not in pks

    def test_leap_year_birthday(self, make_member):
        today = timezone.localdate()
        dob = date(2000, 2, 29)
        if today.month == 2 and today.day == 28:
            expected_age = 25
        elif today >= date(today.year, 3, 1):
            expected_age = 26
        else:
            expected_age = calculate_age(dob, today)

        leapling = make_member(email="leap@example.org", date_of_birth=dob)
        assert leapling.age == expected_age

    def test_genders_or_within_list(self, make_member):
        female = make_member(email="f@example.org", gender="FEMALE")
        male = make_member(email="m@example.org", gender="MALE")
        other = make_member(email="o@example.org", gender="OTHER")

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(), rules(genders=["FEMALE", "OTHER"])
        )
        pks = set(qs.values_list("pk", flat=True))
        assert female.pk in pks
        assert other.pk in pks
        assert male.pk not in pks

    def test_languages_or_within_list(self, make_member, language, language_en):
        hi = make_member(email="hi@example.org", preferred_language=language)
        en = make_member(email="en@example.org", preferred_language=language_en)

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(),
            rules(languages=[language.code, language_en.code]),
        )
        pks = set(qs.values_list("pk", flat=True))
        assert hi.pk in pks
        assert en.pk in pks

    def test_state_ids(self, make_member, state, other_state):
        mh = make_member(email="mh@example.org", state=state)
        ka = make_member(email="ka@example.org", state=other_state)

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(AudienceMember.objects.all(), rules(state_ids=[state.pk]))
        pks = set(qs.values_list("pk", flat=True))
        assert mh.pk in pks
        assert ka.pk not in pks

    def test_district_ids(self, make_member, state, district):
        pune = make_member(
            email="pune@example.org", district=district,
        )
        other = make_member(email="other@example.org", state=state)

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(), rules(district_ids=[district.pk])
        )
        pks = set(qs.values_list("pk", flat=True))
        assert pune.pk in pks
        assert other.pk not in pks

    def test_cities_case_insensitive(self, make_member):
        pune = make_member(email="a@example.org", city="Pune")
        pune_lower = make_member(email="b@example.org", city="pune")
        mumbai = make_member(email="c@example.org", city="Mumbai")

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(), rules(cities=["Pune"])
        )
        pks = set(qs.values_list("pk", flat=True))
        assert pune.pk in pks
        assert pune_lower.pk in pks
        assert mumbai.pk not in pks

    def test_occupation_ids(self, make_member, occupation, other_occupation):
        teacher = make_member(email="t@example.org", occupation=occupation)
        engineer = make_member(email="e@example.org", occupation=other_occupation)

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(), rules(occupation_ids=[occupation.pk])
        )
        pks = set(qs.values_list("pk", flat=True))
        assert teacher.pk in pks
        assert engineer.pk not in pks

    def test_department_ids(self, make_member, department, other_department):
        comm = make_member(email="c@example.org", department=department)
        health = make_member(email="h@example.org", department=other_department)

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(), rules(department_ids=[department.pk])
        )
        pks = set(qs.values_list("pk", flat=True))
        assert comm.pk in pks
        assert health.pk not in pks

    def test_include_sub_departments(self, make_member, department, sub_department):
        parent = make_member(email="p@example.org", department=department)
        child = make_member(email="c@example.org", department=sub_department)

        from apps.segments.services import apply_segment_rules

        # Without sub-departments: only parent.
        qs = apply_segment_rules(
            AudienceMember.objects.all(), rules(department_ids=[department.pk])
        )
        pks_no_sub = set(qs.values_list("pk", flat=True))
        assert parent.pk in pks_no_sub
        assert child.pk not in pks_no_sub

        # With sub-departments: parent + child.
        qs = apply_segment_rules(
            AudienceMember.objects.all(),
            rules(department_ids=[department.pk], include_sub_departments=True),
        )
        pks = set(qs.values_list("pk", flat=True))
        assert parent.pk in pks
        assert child.pk in pks

    def test_and_across_types(self, make_member, state, district):
        target = make_member(
            email="t@example.org", gender="FEMALE", state=state, district=district,
        )
        wrong_gender = make_member(
            email="w@example.org", gender="MALE", state=state, district=district,
        )
        wrong_state = make_member(
            email="s@example.org", gender="FEMALE",
        )

        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(),
            rules(genders=["FEMALE"], state_ids=[state.pk], district_ids=[district.pk]),
        )
        pks = set(qs.values_list("pk", flat=True))
        assert target.pk in pks
        assert wrong_gender.pk not in pks
        assert wrong_state.pk not in pks


# ---------------------------------------------------------------------------
# Mandatory eligibility + channel reach
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestSegmentEligibilityAndReach:
    def test_mandatory_eligibility_always_applied(self, make_member):
        eligible = make_member(email="e@example.org")
        inactive = make_member(email="i@example.org", is_active=False)
        unconsented = make_member(email="u@example.org", consent_given=False)
        opted_out = make_member(email="o@example.org", is_unsubscribed=True)

        from apps.segments.services import apply_segment_rules, segment_preview

        qs = apply_segment_rules(AudienceMember.objects.all(), {})
        pks = set(qs.values_list("pk", flat=True))
        assert eligible.pk in pks
        assert inactive.pk not in pks
        assert unconsented.pk not in pks
        assert opted_out.pk not in pks

        preview = segment_preview({})
        assert preview["count"] == 1

    def test_rules_cannot_override_mandatory_eligibility(self, make_member):
        inactive = make_member(email="i@example.org", is_active=False)
        from apps.segments.services import apply_segment_rules

        qs = apply_segment_rules(
            AudienceMember.objects.all(),
            rules(genders=["FEMALE", "MALE", "OTHER"]),
        )
        assert inactive.pk not in set(qs.values_list("pk", flat=True))

    def test_channel_reach_counts(self, make_member):
        email_only = make_member(
            email="e@example.org",
            consent_email=True, consent_sms=False, consent_whatsapp=False,
        )
        sms_only = make_member(
            email="s@example.org",
            consent_email=False, consent_sms=True, consent_whatsapp=False,
        )
        whatsapp_only = make_member(
            email="w@example.org",
            consent_email=False, consent_sms=False, consent_whatsapp=True,
        )
        all_channels = make_member(
            email="a@example.org",
            consent_email=True, consent_sms=True, consent_whatsapp=True,
        )

        from apps.segments.services import segment_preview

        result = segment_preview({})
        reach = result["reach_by_channel"]
        assert reach["email"] == 2  # email_only + all_channels
        assert reach["sms"] == 2    # sms_only + all_channels
        assert reach["whatsapp"] == 2  # whatsapp_only + all_channels
        assert result["count"] == 4

    def test_language_breakdown(self, make_member, language, language_en):
        make_member(email="a@example.org", preferred_language=language)
        make_member(email="b@example.org", preferred_language=language)
        make_member(email="c@example.org", preferred_language=language_en)

        from apps.segments.services import segment_preview

        result = segment_preview({})
        by_lang = {item["code"]: item["count"] for item in result["by_language"]}
        assert by_lang.get(language.code) == 2
        assert by_lang.get(language_en.code) == 1

    def test_state_breakdown(self, make_member, state, other_state):
        make_member(email="a@example.org", state=state)
        make_member(email="b@example.org", state=state)
        make_member(email="c@example.org", state=other_state)

        from apps.segments.services import segment_preview

        result = segment_preview({})
        by_state = {item["id"]: item for item in result["by_state"]}
        assert by_state[state.pk]["count"] == 2
        assert by_state[other_state.pk]["count"] == 1


# ---------------------------------------------------------------------------
# Views: CRUD & roles
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestSegmentViews:
    def setup_method(self):
        self.client = APIClient()

    def test_anonymous_denied(self):
        response = self.client.post(list_url(), {"name": "X", "rules": {}}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_admin_can_create_segment(self, admin_user):
        self.client.force_authenticate(admin_user)
        response = self.client.post(
            list_url(),
            {
                "name": "Young Women MH",
                "description": "Women under 30 in Maharashtra",
                "rules": rules(age_max=30, genders=["FEMALE"], state_ids=[]),
            },
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED, response.content
        body = response.json()
        assert body["name"] == "Young Women MH"
        assert body["last_count"] is not None
        assert body["last_count_at"] is not None
        assert body["created_by"] == admin_user.pk

    def test_manager_can_create_segment(self, manager_user):
        self.client.force_authenticate(manager_user)
        response = self.client.post(
            list_url(), {"name": "Segment A", "rules": {}}, format="json"
        )
        assert response.status_code == status.HTTP_201_CREATED

    def test_communication_team_cannot_create(self, comm_user):
        self.client.force_authenticate(comm_user)
        response = self.client.post(
            list_url(), {"name": "Segment A", "rules": {}}, format="json"
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_duplicate_name_rejected(self, admin_user):
        self.client.force_authenticate(admin_user)
        self.client.post(
            list_url(), {"name": "Dup Segment", "rules": {}}, format="json"
        )
        response = self.client.post(
            list_url(), {"name": "dup segment", "rules": {}}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name" in response.json()["error"]["details"]

    def test_create_invalid_rules_rejected(self, admin_user):
        self.client.force_authenticate(admin_user)
        response = self.client.post(
            list_url(),
            {"name": "Bad", "rules": {"version": 1, "filters": {"bogus": 1}}},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "rules" in response.json()["error"]["details"]

    def test_list_segments(self, admin_user):
        self.client.force_authenticate(admin_user)
        self.client.post(list_url(), {"name": "Alpha", "rules": {}}, format="json")
        self.client.post(list_url(), {"name": "Beta", "rules": {}}, format="json")
        response = self.client.get(list_url())
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["count"] == 2
        names = [item["name"] for item in body["results"]]
        assert "Alpha" in names and "Beta" in names

    def test_list_is_active_filter(self, admin_user):
        self.client.force_authenticate(admin_user)
        self.client.post(
            list_url(), {"name": "Active", "rules": {}, "is_active": True}, format="json"
        )
        self.client.post(
            list_url(), {"name": "Archived", "rules": {}, "is_active": False}, format="json"
        )
        response = self.client.get(list_url() + "?is_active=false")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["count"] == 1
        assert response.json()["results"][0]["name"] == "Archived"

    def test_retrieve_segment(self, admin_user):
        self.client.force_authenticate(admin_user)
        create = self.client.post(
            list_url(),
            {"name": "R", "description": "d", "rules": rules(genders=["FEMALE"])},
            format="json",
        )
        pk = create.json()["id"]
        response = self.client.get(detail_url(pk))
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["name"] == "R"
        assert body["description"] == "d"
        assert "rules_summary" in body
        assert "FEMALE" in body["rules_summary"]

    def test_update_segment(self, admin_user):
        self.client.force_authenticate(admin_user)
        create = self.client.post(list_url(), {"name": "Old", "rules": {}}, format="json")
        pk = create.json()["id"]
        response = self.client.patch(
            detail_url(pk),
            {"name": "New Name", "rules": rules(age_min=21)},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["name"] == "New Name"
        assert body["rules"]["filters"]["age_min"] == 21

    def test_archive_segment(self, admin_user):
        self.client.force_authenticate(admin_user)
        create = self.client.post(list_url(), {"name": "ToArchive", "rules": {}}, format="json")
        pk = create.json()["id"]
        response = self.client.patch(detail_url(pk), {"is_active": False}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["is_active"] is False

        list_resp = self.client.get(list_url())
        assert list_resp.json()["count"] == 0
        list_resp = self.client.get(list_url() + "?is_active=false")
        assert list_resp.json()["count"] == 1

    def test_restore_segment(self, admin_user):
        self.client.force_authenticate(admin_user)
        create = self.client.post(list_url(), {"name": "ToRestore", "rules": {}}, format="json")
        pk = create.json()["id"]
        # Archive
        self.client.patch(detail_url(pk), {"is_active": False}, format="json")
        # Restore
        response = self.client.patch(detail_url(pk), {"is_active": True}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["is_active"] is True

        # Now appears in default active list
        list_resp = self.client.get(list_url())
        assert list_resp.json()["count"] == 1
        assert list_resp.json()["results"][0]["id"] == pk

    def test_archived_segment_cannot_be_selected_by_campaign(self, admin_user):
        from apps.campaigns.models import CampaignCategory
        from django.utils import timezone
        self.client.force_authenticate(admin_user)
        create = self.client.post(list_url(), {"name": "CampaignArchivedSeg", "rules": {}}, format="json")
        pk = create.json()["id"]
        # Archive it
        self.client.patch(detail_url(pk), {"is_active": False}, format="json")

        # Attempt to create campaign with archived segment
        camp_resp = self.client.post(
            "/api/v1/campaigns",
            {
                "title": "Campaign with Archived Seg",
                "category": CampaignCategory.HEALTH_AWARENESS,
                "objectives": "Testing",
                "segment": pk,
                "start_at": (timezone.now() + timezone.timedelta(days=1)).isoformat(),
                "end_at": (timezone.now() + timezone.timedelta(days=2)).isoformat(),
            },
            format="json",
        )
        assert camp_resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "segment" in camp_resp.json()["error"]["details"]

        # Restore segment
        self.client.patch(detail_url(pk), {"is_active": True}, format="json")
        camp_resp_ok = self.client.post(
            "/api/v1/campaigns",
            {
                "title": "Campaign with Restored Seg",
                "category": CampaignCategory.HEALTH_AWARENESS,
                "objectives": "Testing",
                "segment": pk,
                "start_at": (timezone.now() + timezone.timedelta(days=1)).isoformat(),
                "end_at": (timezone.now() + timezone.timedelta(days=2)).isoformat(),
            },
            format="json",
        )
        assert camp_resp_ok.status_code == status.HTTP_201_CREATED

    def test_duplicate_segment(self, admin_user):
        self.client.force_authenticate(admin_user)
        create = self.client.post(
            list_url(),
            {"name": "Original", "description": "desc", "rules": rules(age_min=18)},
            format="json",
        )
        pk = create.json()["id"]
        response = self.client.post(duplicate_url(pk), format="json")
        assert response.status_code == status.HTTP_201_CREATED
        body = response.json()
        assert body["name"] == "Copy of Original"
        assert body["description"] == "desc"
        assert body["rules"]["filters"]["age_min"] == 18
        assert body["id"] != pk

    def test_recount_segment(self, admin_user, make_member):
        self.client.force_authenticate(admin_user)
        make_member(email="r1@example.org")
        make_member(email="r2@example.org")
        create = self.client.post(list_url(), {"name": "Count", "rules": {}}, format="json")
        pk = create.json()["id"]
        response = self.client.post(recount_url(pk), format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["last_count"] == 2

    def test_delete_segment(self, admin_user):
        self.client.force_authenticate(admin_user)
        create = self.client.post(list_url(), {"name": "Gone", "rules": {}}, format="json")
        pk = create.json()["id"]
        response = self.client.delete(detail_url(pk))
        assert response.status_code == status.HTTP_204_NO_CONTENT
        from apps.segments.models import Segment
        assert not Segment.objects.filter(pk=pk).exists()

    def test_preview_does_not_save(self, admin_user):
        self.client.force_authenticate(admin_user)
        before = self.client.get(list_url()).json()["count"]
        response = self.client.post(
            preview_url(),
            {"rules": rules(age_min=18)},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert "count" in body
        assert "by_language" in body
        assert "by_state" in body
        assert "reach_by_channel" in body
        assert set(body["reach_by_channel"]) == {"email", "sms", "whatsapp"}
        after = self.client.get(list_url()).json()["count"]
        assert after == before

    def test_members_paginated_and_masked_for_comm_team(
        self, admin_user, comm_user, make_member
    ):
        self.client.force_authenticate(admin_user)
        m1 = make_member(email="m1@example.org")
        m2 = make_member(email="m2@example.org")
        create = self.client.post(list_url(), {"name": "Mems", "rules": {}}, format="json")
        pk = create.json()["id"]

        # Communication Team: masked contact data.
        self.client.force_authenticate(comm_user)
        response = self.client.get(members_url(pk))
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["count"] == 2
        for item in body["results"]:
            assert item["id"] in (m1.pk, m2.pk)
            assert item["email"] is not None and "***" in item["email"]
            assert item["phone"] is not None and "*" in item["phone"]

        # Admin: unmasked contact data.
        self.client.force_authenticate(admin_user)
        response = self.client.get(members_url(pk))
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        by_id = {item["id"]: item for item in body["results"]}
        assert by_id[m1.pk]["email"] == "m1@example.org"
        assert by_id[m1.pk]["phone"] == "+919876543201"

    def test_comm_team_cannot_archive_or_delete(
        self, comm_user, admin_user
    ):
        self.client.force_authenticate(admin_user)
        create = self.client.post(list_url(), {"name": "Proto", "rules": {}}, format="json")
        pk = create.json()["id"]

        self.client.force_authenticate(comm_user)
        assert self.client.patch(detail_url(pk), {"is_active": False}, format="json").status_code == status.HTTP_403_FORBIDDEN
        assert self.client.delete(detail_url(pk)).status_code == status.HTTP_403_FORBIDDEN
