"""Shared fixtures for segment tests."""
from datetime import date, timedelta

import pytest

from apps.accounts.models import User, UserRole, UserStatus
from apps.masters.models import District, Language, Occupation, State
from apps.organizations.models import Department, Organization


@pytest.fixture
def language(db):
    language, _ = Language.objects.get_or_create(
        code="hi",
        defaults={
            "name": "Hindi",
            "native_name": "हिन्दी",
            "script": "Devanagari",
            "sort_order": 1,
        },
    )
    return language


@pytest.fixture
def language_en(db):
    language, _ = Language.objects.get_or_create(
        code="en",
        defaults={
            "name": "English",
            "native_name": "English",
            "script": "Latin",
            "sort_order": 2,
        },
    )
    return language


@pytest.fixture
def language_mr(db):
    language, _ = Language.objects.get_or_create(
        code="mr",
        defaults={
            "name": "Marathi",
            "native_name": "मराठी",
            "script": "Devanagari",
            "sort_order": 3,
        },
    )
    return language


@pytest.fixture
def state(db):
    state, _ = State.objects.get_or_create(code="MH", defaults={"name": "Maharashtra"})
    return state


@pytest.fixture
def other_state(db):
    state, _ = State.objects.get_or_create(code="KA", defaults={"name": "Karnataka"})
    return state


@pytest.fixture
def district(db, state):
    district, _ = District.objects.get_or_create(
        state=state, name="Pune", defaults={"lgd_code": "MH001"}
    )
    return district


@pytest.fixture
def other_district(db, other_state):
    district, _ = District.objects.get_or_create(
        state=other_state, name="Bengaluru", defaults={"lgd_code": "KA001"}
    )
    return district


@pytest.fixture
def occupation(db):
    occupation, _ = Occupation.objects.get_or_create(
        name="Teacher", defaults={"sort_order": 1}
    )
    return occupation


@pytest.fixture
def other_occupation(db):
    occupation, _ = Occupation.objects.get_or_create(
        name="Engineer", defaults={"sort_order": 2}
    )
    return occupation


@pytest.fixture
def department(db):
    org, _ = Organization.objects.get_or_create(name="SANDESH")
    department, _ = Department.objects.get_or_create(
        organization=org, code="COMM", defaults={"name": "Communications"}
    )
    return department


@pytest.fixture
def sub_department(db, department):
    sub, _ = Department.objects.get_or_create(
        organization=department.organization,
        code="COMM-SOC",
        defaults={"name": "Social Media", "parent": department},
    )
    return sub


@pytest.fixture
def other_department(db):
    org, _ = Organization.objects.get_or_create(name="SANDESH")
    department, _ = Department.objects.get_or_create(
        organization=org, code="HEALTH", defaults={"name": "Health"}
    )
    return department


def _user(email, role):
    return User.objects.create_user(
        email=email,
        password="ValidPassword123!",
        full_name=f"{role.title()} User",
        status=UserStatus.ACTIVE,
        role=role,
    )


@pytest.fixture
def admin_user(db):
    return _user("seg_admin@sandesh.gov.in", UserRole.ADMIN)


@pytest.fixture
def manager_user(db):
    return _user("seg_manager@sandesh.gov.in", UserRole.CAMPAIGN_MANAGER)


@pytest.fixture
def comm_user(db):
    return _user("seg_comm@sandesh.gov.in", UserRole.COMMUNICATION_TEAM)


@pytest.fixture
def today():
    from django.utils import timezone

    return timezone.localdate()


@pytest.fixture
def make_member(language, state):
    """Return a factory that creates an eligible AudienceMember.

    Contacts are auto-de-duplicated so multiple members in one test never
    collide on the unique email / phone indexes.
    """
    from apps.audience.models import AudienceMember

    counter = {"n": 0}

    def factory(**overrides):
        dob = overrides.pop("date_of_birth", None)
        counter["n"] += 1
        n = counter["n"]
        data = {
            "full_name": overrides.pop("full_name", f"Member {n}"),
            "email": overrides.pop("email", f"member{n}@example.org"),
            "phone": overrides.pop("phone", f"98765432{n:02d}"),
            "date_of_birth": dob,
            "gender": overrides.pop("gender", ""),
            "preferred_language": overrides.pop("preferred_language", language),
            "state": overrides.pop("state", state),
            "district": overrides.pop("district", None),
            "city": overrides.pop("city", ""),
            "occupation": overrides.pop("occupation", None),
            "department": overrides.pop("department", None),
            "consent_given": overrides.pop("consent_given", True),
            "consent_source": "Registration form 2026",
            "consent_email": overrides.pop("consent_email", True),
            "consent_sms": overrides.pop("consent_sms", True),
            "consent_whatsapp": overrides.pop("consent_whatsapp", True),
            "is_active": overrides.pop("is_active", True),
            "is_unsubscribed": overrides.pop("is_unsubscribed", False),
        }
        if overrides:
            raise TypeError(f"Unexpected member overrides: {overrides.keys()}")
        return AudienceMember.objects.create(**data)

    return factory
