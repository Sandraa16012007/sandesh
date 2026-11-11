"""Shared fixtures for audience tests."""
from datetime import date, timedelta

import pytest

from apps.accounts.models import User, UserRole, UserStatus
from apps.masters.models import District, Language, Occupation, State
from apps.organizations.models import Department, Organization


@pytest.fixture
def language(db):
    return Language.objects.create(
        code="hi", name="Hindi", native_name="हिन्दी", script="Devanagari", sort_order=1
    )


@pytest.fixture
def language_en(db):
    return Language.objects.create(
        code="en", name="English", native_name="English", script="Latin", sort_order=2
    )


@pytest.fixture
def state(db):
    return State.objects.create(code="MH", name="Maharashtra")


@pytest.fixture
def other_state(db):
    return State.objects.create(code="KA", name="Karnataka")


@pytest.fixture
def district(db, state):
    return District.objects.create(state=state, name="Pune", lgd_code="MH001")


@pytest.fixture
def other_district(db, other_state):
    return District.objects.create(state=other_state, name="Bengaluru", lgd_code="KA001")


@pytest.fixture
def occupation(db):
    return Occupation.objects.create(name="Teacher", sort_order=1)


@pytest.fixture
def department(db):
    org = Organization.objects.create(name="SANDESH")
    return Department.objects.create(organization=org, name="Communications", code="COMM")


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
