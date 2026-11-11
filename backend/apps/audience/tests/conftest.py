"""Shared fixtures for audience tests."""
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
def department(db):
    org, _ = Organization.objects.get_or_create(name="SANDESH")
    department, _ = Department.objects.get_or_create(
        organization=org, code="COMM", defaults={"name": "Communications"}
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
    return _user("audience_admin@sandesh.gov.in", UserRole.ADMIN)


@pytest.fixture
def manager_user(db):
    return _user("audience_manager@sandesh.gov.in", UserRole.CAMPAIGN_MANAGER)


@pytest.fixture
def comm_user(db):
    return _user("audience_comm@sandesh.gov.in", UserRole.COMMUNICATION_TEAM)


@pytest.fixture
def age_18():
    return date.today() - timedelta(days=18 * 365 + 5)
