"""
Audience module tests (PRD Sections 8.3, 9.5, 10.7, 11, 15).

Covers model constraints, CRUD/validation, duplicate detection, E.164
normalisation, age/DOB boundaries, state-district consistency, consent and
opt-out, role permissions, masking, filters, ordering, pagination, stats,
bulk status and Admin-only hard delete.
"""
from datetime import date, timedelta

import pytest
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import UserRole
from apps.audience.models import AudienceMember, Gender
from apps.audience.utils import calculate_age, normalize_phone, shift_years


def make_payload(language, state, **overrides):
    data = {
        "full_name": "Asha Verma",
        "email": "asha@example.org",
        "phone": "9876543210",
        "date_of_birth": "1992-04-18",
        "gender": Gender.FEMALE,
        "preferred_language": language.code,
        "state": state.pk,
        "consent_given": True,
        "consent_source": "Registration form 2026",
    }
    data.update(overrides)
    return data


def create_member(language, state, **overrides):
    data = make_payload(language, state, **overrides)
    return AudienceMember.objects.create(
        full_name=data["full_name"],
        email=data.get("email"),
        phone=data.get("phone"),
        date_of_birth=data.get("date_of_birth") or None,
        gender=data.get("gender") or "",
        preferred_language=language,
        state=state,
        consent_given=data["consent_given"],
        consent_source=data["consent_source"],
        is_active=overrides.get("is_active", True),
    )


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
class TestUtils:
    def test_phone_normalises_indian_number(self):
        assert normalize_phone("9876543210") == "+919876543210"
        assert normalize_phone("+91 98765 43210") == "+919876543210"
        assert normalize_phone("0091 98765 43210") == "+919876543210"

    def test_invalid_phone_rejected(self):
        with pytest.raises(ValueError):
            normalize_phone("12345")
        with pytest.raises(ValueError):
            normalize_phone("not-a-phone")

    def test_age_birthday_is_inclusive(self):
        today = date(2026, 4, 18)
        assert calculate_age(date(2000, 4, 18), today) == 26
        assert calculate_age(date(2000, 4, 19), today) == 25

    def test_age_none_without_dob(self):
        assert calculate_age(None) is None

    def test_shift_years_clamps_leap_day(self):
        assert shift_years(date(2000, 2, 29), 1) == date(2001, 2, 28)
        assert shift_years(date(2000, 2, 29), 4) == date(2004, 2, 29)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
@pytest.mark.django_db
class TestAudienceModel:
    def test_lowercases_email_on_save(self, language, state):
        member = create_member(language, state, email="ASHA@Example.ORG")
        assert member.email == "asha@example.org"

    def test_contact_method_required(self, language, state):
        with pytest.raises(IntegrityError):
            create_member(language, state, email=None, phone=None)

    def test_email_uniqueness_is_case_insensitive(self, language, state):
        create_member(language, state, email="dup@example.org")
        with pytest.raises(IntegrityError):
            create_member(
                language,
                state,
                email="DUP@example.org",
                phone="9876543211",
            )

    def test_district_must_belong_to_state(self, language, state, other_district):
        member = AudienceMember(
            full_name="Asha Verma",
            email="asha@example.org",
            preferred_language=language,
            state=state,
            district=other_district,
        )
        with pytest.raises(Exception):
            member.full_clean()

    def test_eligible_excludes_inactive_unconsented_and_opted_out(self, language, state):
        active = create_member(language, state, email="a@example.org", phone="9876543200")
        inactive = create_member(
            language, state, email="b@example.org", phone="9876543201", is_active=False
        )
        unconsented = create_member(
            language, state, email="c@example.org", phone="9876543202"
        )
        unconsented.consent_given = False
        unconsented.consent_source = ""
        unconsented.save()
        opted_out = create_member(language, state, email="d@example.org", phone="9876543203")
        opted_out.is_unsubscribed = True
        opted_out.save()

        assert list(AudienceMember.objects.eligible()) == [active]


# ---------------------------------------------------------------------------
# CRUD & validation
# ---------------------------------------------------------------------------
@pytest.mark.django_db
class TestAudienceCrud:
    def setup_method(self):
        self.client = APIClient()

    def test_anonymous_denied(self):
        response = self.client.get(reverse("audience:audience-list"))
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_admin_can_create(self, admin_user, language, state):
        self.client.force_authenticate(admin_user)
        response = self.client.post(
            reverse("audience:audience-list"),
            make_payload(language, state),
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED, response.content
        body = response.json()
        assert body["phone"] == "+919876543210"
        assert body["email"] == "asha@example.org"
        assert body["age"] is not None
        assert body["preferred_language"]["code"] == "hi"
        assert body["state"]["id"] == state.pk
        assert body["consent_email"] is True
        assert body["consent_sms"] is True
        assert body["consent_whatsapp"] is True
        assert body["consent_push"] is True
        assert body["created_by"] == admin_user.pk

    def test_campaign_manager_can_create(self, manager_user, language, state):
        self.client.force_authenticate(manager_user)
        response = self.client.post(
            reverse("audience:audience-list"),
            make_payload(language, state),
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED

    def test_communication_team_cannot_create(self, comm_user, language, state):
        self.client.force_authenticate(comm_user)
        response = self.client.post(
            reverse("audience:audience-list"),
            make_payload(language, state),
            format="json",
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_contact_method_required(self, admin_user, language, state):
        self.client.force_authenticate(admin_user)
        payload = make_payload(language, state, email=None, phone=None)
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "non_field_errors" in response.json()["error"]["details"]

    def test_invalid_phone_rejected(self, admin_user, language, state):
        self.client.force_authenticate(admin_user)
        payload = make_payload(language, state, phone="12345")
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "phone" in response.json()["error"]["details"]

    def test_future_dob_rejected(self, admin_user, language, state):
        self.client.force_authenticate(admin_user)
        future = (date.today() + timedelta(days=1)).isoformat()
        payload = make_payload(language, state, date_of_birth=future)
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "date_of_birth" in response.json()["error"]["details"]

    def test_district_must_belong_to_state(self, admin_user, language, state, other_district):
        self.client.force_authenticate(admin_user)
        payload = make_payload(language, state, district=other_district.pk)
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "district" in response.json()["error"]["details"]

    def test_consent_source_required(self, admin_user, language, state):
        self.client.force_authenticate(admin_user)
        payload = make_payload(language, state, consent_source="")
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "consent_source" in response.json()["error"]["details"]

    def test_channel_consent_requires_overall_consent(self, admin_user, language, state):
        self.client.force_authenticate(admin_user)
        payload = make_payload(
            language, state, consent_given=False, consent_source="", consent_email=True
        )
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "consent_given" in response.json()["error"]["details"]

    def test_detail_and_patch(self, admin_user, language, state):
        member = create_member(language, state)
        self.client.force_authenticate(admin_user)
        detail_url = reverse("audience:audience-detail", kwargs={"pk": member.pk})

        response = self.client.get(detail_url)
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["full_name"] == "Asha Verma"

        response = self.client.patch(
            detail_url, {"full_name": "Asha V. Verma"}, format="json"
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["full_name"] == "Asha V. Verma"

    def test_duplicate_email_is_case_insensitive(self, admin_user, language, state):
        create_member(language, state, email="asha@example.org")
        self.client.force_authenticate(admin_user)
        payload = make_payload(
            language, state, email="ASHA@example.org", phone="9876543211"
        )
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        body = response.json()["error"]
        assert body["code"] == "duplicate"
        assert body["details"]["email"]

    def test_duplicate_phone_after_normalisation(self, admin_user, language, state):
        create_member(language, state, phone="9876543210")
        self.client.force_authenticate(admin_user)
        payload = make_payload(
            language, state, email="other@example.org", phone="+91 98765 43210"
        )
        response = self.client.post(
            reverse("audience:audience-list"), payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        body = response.json()["error"]
        assert body["code"] == "duplicate"
        assert body["details"]["phone"]


# ---------------------------------------------------------------------------
# Permissions & masking
# ---------------------------------------------------------------------------
@pytest.mark.django_db
class TestAudiencePermissions:
    def setup_method(self):
        self.client = APIClient()

    def test_comm_team_list_is_masked(self, comm_user, language, state):
        create_member(language, state)
        self.client.force_authenticate(comm_user)
        response = self.client.get(reverse("audience:audience-list"))
        assert response.status_code == status.HTTP_200_OK
        result = response.json()["results"][0]
        assert result["email"] == "a***@example.org"
        assert result["phone"] == "+91 98******10"

    def test_comm_team_detail_is_masked(self, comm_user, language, state):
        member = create_member(language, state)
        self.client.force_authenticate(comm_user)
        response = self.client.get(
            reverse("audience:audience-detail", kwargs={"pk": member.pk})
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["email"] == "a***@example.org"

    def test_admin_sees_unmasked(self, admin_user, language, state):
        create_member(language, state)
        self.client.force_authenticate(admin_user)
        response = self.client.get(reverse("audience:audience-list"))
        assert response.json()["results"][0]["email"] == "asha@example.org"

    def test_campaign_manager_cannot_delete(self, manager_user, language, state):
        member = create_member(language, state)
        self.client.force_authenticate(manager_user)
        response = self.client.delete(
            reverse("audience:audience-detail", kwargs={"pk": member.pk})
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_can_delete(self, admin_user, language, state):
        member = create_member(language, state)
        self.client.force_authenticate(admin_user)
        response = self.client.delete(
            reverse("audience:audience-detail", kwargs={"pk": member.pk})
        )
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not AudienceMember.objects.filter(pk=member.pk).exists()

    def test_comm_team_cannot_write(self, comm_user, language, state):
        member = create_member(language, state)
        self.client.force_authenticate(comm_user)
        response = self.client.patch(
            reverse("audience:audience-detail", kwargs={"pk": member.pk}),
            {"full_name": "Changed Name"},
            format="json",
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN


# ---------------------------------------------------------------------------
# Filters, ordering, pagination
# ---------------------------------------------------------------------------
@pytest.mark.django_db
class TestAudienceFilters:
    def setup_method(self):
        self.client = APIClient()

    def _seed(self, language, state):
        create_member(
            language,
            state,
            email="asha@example.org",
            phone="9876543200",
            full_name="Asha Verma",
        )
        create_member(
            language,
            state,
            email="bob@example.org",
            phone="9876543201",
            full_name="Bob Singh",
            gender=Gender.MALE,
            date_of_birth="1980-01-01",
        )
        create_member(
            language,
            state,
            email="chitra@example.org",
            phone="9876543202",
            full_name="Chitra Rao",
            gender=Gender.FEMALE,
            is_active=False,
        )

    def test_search_by_name_email_and_phone(self, admin_user, language, state):
        self._seed(language, state)
        self.client.force_authenticate(admin_user)
        url = reverse("audience:audience-list")

        assert self.client.get(url, {"search": "Bob"}).json()["count"] == 1
        assert self.client.get(url, {"search": "chitra@"}).json()["count"] == 1
        assert self.client.get(url, {"search": "43202"}).json()["count"] == 1

    def test_gender_and_active_filters(self, admin_user, language, state):
        self._seed(language, state)
        self.client.force_authenticate(admin_user)
        url = reverse("audience:audience-list")

        assert self.client.get(url, {"gender": Gender.MALE}).json()["count"] == 1
        assert self.client.get(url, {"is_active": "false"}).json()["count"] == 1
        assert self.client.get(url, {"is_active": "true"}).json()["count"] == 2

    def test_age_filter_excludes_missing_dob(self, admin_user, language, state):
        self._seed(language, state)
        self.client.force_authenticate(admin_user)
        url = reverse("audience:audience-list")

        # Bob born 1980 (~46); others born 1992 (~34).
        body = self.client.get(url, {"age_min": 40}).json()
        assert body["count"] == 1
        names = {row["full_name"] for row in body["results"]}
        assert names == {"Bob Singh"}

    def test_age_max_includes_boundary(self, admin_user, language, state):
        dob = shift_years(date.today(), -30)
        create_member(
            language,
            state,
            email="thirty@example.org",
            phone="9876543299",
            date_of_birth=dob.isoformat(),
        )
        self.client.force_authenticate(admin_user)
        url = reverse("audience:audience-list")
        assert self.client.get(url, {"age_max": 30}).json()["count"] == 1
        assert self.client.get(url, {"age_min": 31}).json()["count"] == 0

    def test_ordering(self, admin_user, language, state):
        self._seed(language, state)
        self.client.force_authenticate(admin_user)
        url = reverse("audience:audience-list")
        names = [r["full_name"] for r in self.client.get(url, {"ordering": "full_name"}).json()["results"]]
        assert names == sorted(names)
        names_desc = [r["full_name"] for r in self.client.get(url, {"ordering": "-full_name"}).json()["results"]]
        assert names_desc == sorted(names, reverse=True)

    def test_invalid_ordering_rejected(self, admin_user, language, state):
        self.client.force_authenticate(admin_user)
        response = self.client.get(
            reverse("audience:audience-list"), {"ordering": "password"}
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_page_size_limits(self, admin_user, language, state):
        for index in range(12):
            create_member(
                language,
                state,
                email=f"user{index}@example.org",
                phone=f"98765433{index:02d}",
                full_name=f"User {index:02d}",
            )
        self.client.force_authenticate(admin_user)
        url = reverse("audience:audience-list")
        body = self.client.get(url, {"page_size": 10}).json()
        assert body["count"] == 12
        assert len(body["results"]) == 10


# ---------------------------------------------------------------------------
# Stats & status actions
# ---------------------------------------------------------------------------
@pytest.mark.django_db
class TestAudienceStatsAndActions:
    def setup_method(self):
        self.client = APIClient()

    def test_stats_counts(self, admin_user, language, state):
        create_member(language, state, email="a@example.org", phone="9876543200")
        inactive = create_member(
            language, state, email="b@example.org", phone="9876543201"
        )
        inactive.is_active = False
        inactive.save()
        opted = create_member(language, state, email="c@example.org", phone="9876543202")
        opted.is_unsubscribed = True
        opted.save()

        self.client.force_authenticate(admin_user)
        body = self.client.get(reverse("audience:audience-stats")).json()
        assert body["total"] == 3
        assert body["active"] == 2
        assert body["inactive"] == 1
        assert body["opted_out"] == 1
        assert body["by_language"][0]["code"] == "hi"
        assert body["by_state"][0]["id"] == state.pk

    def test_activate_deactivate_opt_out(self, admin_user, language, state):
        member = create_member(language, state)
        self.client.force_authenticate(admin_user)
        base = reverse("audience:audience-detail", kwargs={"pk": member.pk})

        response = self.client.post(reverse("audience:audience-deactivate", kwargs={"pk": member.pk}))
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["is_active"] is False
        assert response.json()["deactivated_at"] is not None

        response = self.client.post(reverse("audience:audience-activate", kwargs={"pk": member.pk}))
        assert response.json()["is_active"] is True
        assert response.json()["deactivated_at"] is None

        response = self.client.post(reverse("audience:audience-opt-out", kwargs={"pk": member.pk}))
        assert response.json()["is_unsubscribed"] is True
        assert response.json()["unsubscribed_at"] is not None

        # still retrievable
        assert self.client.get(base).status_code == status.HTTP_200_OK

    def test_bulk_status(self, admin_user, language, state):
        members = [
            create_member(language, state, email=f"bulk{i}@example.org", phone=f"98765434{i:02d}")
            for i in range(3)
        ]
        self.client.force_authenticate(admin_user)
        response = self.client.post(
            reverse("audience:audience-bulk-status"),
            {"ids": [m.pk for m in members], "is_active": False},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["updated"] == 3
        assert AudienceMember.objects.filter(is_active=True, pk__in=[m.pk for m in members]).count() == 0

    def test_bulk_status_rejects_more_than_500(self, admin_user):
        self.client.force_authenticate(admin_user)
        response = self.client.post(
            reverse("audience:audience-bulk-status"),
            {"ids": list(range(1, 502)), "is_active": False},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
