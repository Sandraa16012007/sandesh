"""Shared fixtures for campaign tests."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User, UserRole, UserStatus
from apps.masters.models import Language, State
from apps.organizations.models import Department, Organization


@pytest.fixture
def language(db):
    language, _ = Language.objects.get_or_create(
        code="hi",
        defaults={"name": "Hindi", "native_name": "हिन्दी", "script": "Devanagari", "sort_order": 1},
    )
    return language


@pytest.fixture
def language_en(db):
    language, _ = Language.objects.get_or_create(
        code="en",
        defaults={"name": "English", "native_name": "English", "script": "Latin", "sort_order": 2},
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
    return _user("camp_admin@sandesh.gov.in", UserRole.ADMIN)


@pytest.fixture
def manager_user(db):
    return _user("camp_manager@sandesh.gov.in", UserRole.CAMPAIGN_MANAGER)


@pytest.fixture
def comm_user(db):
    return _user("camp_comm@sandesh.gov.in", UserRole.COMMUNICATION_TEAM)


@pytest.fixture
def active_segment(db, language, state, department):
    from apps.segments.models import Segment

    return Segment.objects.create(
        name="Active Segment",
        description="An active segment",
        rules={"version": 1, "filters": {}},
        is_active=True,
        created_by=department and None,
    )


@pytest.fixture
def archived_segment(db, language, state, department):
    from apps.segments.models import Segment

    return Segment.objects.create(
        name="Archived Segment",
        description="An archived segment",
        rules={"version": 1, "filters": {}},
        is_active=False,
    )


@pytest.fixture
def future_dt():
    return timezone.now() + timedelta(days=10)


@pytest.fixture
def past_dt():
    return timezone.now() - timedelta(days=10)
