"""Shared fixtures for template tests."""
import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.masters.models import Language
from apps.organizations.models import Organization, Department
from apps.templates.models import ChannelHint, MessageTemplate, TemplateCategory


@pytest.fixture
def language(db):
    lang, _ = Language.objects.get_or_create(
        code="hi",
        defaults={"name": "Hindi", "native_name": "हिन्दी", "script": "Devanagari", "sort_order": 1},
    )
    return lang


@pytest.fixture
def language_en(db):
    lang, _ = Language.objects.get_or_create(
        code="en",
        defaults={"name": "English", "native_name": "English", "script": "Latin", "sort_order": 2},
    )
    return lang


@pytest.fixture
def org(db):
    org, _ = Organization.objects.get_or_create(
        name="Government of Maharashtra",
        defaults={"primary_language": "hi"},
    )
    return org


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
    return _user("tmpl_admin@sandesh.gov.in", UserRole.ADMIN)


@pytest.fixture
def manager_user(db):
    return _user("tmpl_manager@sandesh.gov.in", UserRole.CAMPAIGN_MANAGER)


@pytest.fixture
def comm_user(db):
    return _user("tmpl_comm@sandesh.gov.in", UserRole.COMMUNICATION_TEAM)


@pytest.fixture
def sample_template(db, language, comm_user):
    return MessageTemplate.objects.create(
        name="Public Health Awareness - Hindi",
        category=TemplateCategory.HEALTH_AWARENESS,
        language=language,
        channel_hint=ChannelHint.EMAIL,
        subject="Health Alert: {{campaign_title}}",
        content="Namaste {{recipient_name}}, please visit {{city}} health center. Department: {{department}}.",
        is_active=True,
        created_by=comm_user,
    )

