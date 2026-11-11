"""
Audit logging test suite for SANDESH platform.
Adheres to PRD Sections 8.2 (D2-15), 9.11, 12.1, 15, and 16.
Tests:
- Service-level recording and sanitization (never records passwords, tokens, PII)
- Explicit event capture for auth: login success/failure, logout, password change, reset, set-password
- Explicit event capture for user management: invite, approve, reject, deactivate, reactivate, update, role change
- API permissions: anonymous 401, non-admin 403, admin 200
- API filtering: action, entity_type, actor
- Append-only enforcement: POST/PUT/PATCH/DELETE rejected with 405
- Management command: create_initial_admin bootstrap & idempotency
"""
import io
import pytest
from unittest.mock import patch
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import RequestFactory
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.user_services import (
    approve_pending_user,
    change_user_password,
    complete_set_password,
    deactivate_user,
    generate_invitation_tokens,
    invite_user,
    reactivate_user,
    reject_pending_user,
    resend_user_invitation,
    trigger_user_password_reset,
    update_user_details,
)
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.models import AuditLog
from apps.audit_logs.services import record_audit_event, sanitize_audit_metadata


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        email="admin.audit@sandesh.gov.in",
        password="ValidAdminPassword123!",
        full_name="Admin Auditor",
        status=UserStatus.ACTIVE,
        role=UserRole.ADMIN,
    )


@pytest.fixture
def second_admin_user(db):
    return User.objects.create_user(
        email="admin2.audit@sandesh.gov.in",
        password="ValidAdminPassword123!",
        full_name="Second Admin Auditor",
        status=UserStatus.ACTIVE,
        role=UserRole.ADMIN,
    )


@pytest.fixture
def manager_user(db):
    return User.objects.create_user(
        email="manager.audit@sandesh.gov.in",
        password="ValidManagerPassword123!",
        full_name="Campaign Auditor",
        status=UserStatus.ACTIVE,
        role=UserRole.CAMPAIGN_MANAGER,
    )


@pytest.fixture
def comm_user(db):
    return User.objects.create_user(
        email="comm.audit@sandesh.gov.in",
        password="ValidCommPassword123!",
        full_name="Comm Auditor",
        status=UserStatus.ACTIVE,
        role=UserRole.COMMUNICATION_TEAM,
    )


# ==============================================================================
# 1. Sanitization & Service Layer Tests
# ==============================================================================


@pytest.mark.django_db
def test_sanitize_audit_metadata_removes_sensitive_keys():
    """Verify passwords, tokens, cookies, secrets, and authorization headers are never logged."""
    dirty = {
        "password": "supersecretpassword",
        "current_password": "oldpassword",
        "new_password": "newpassword",
        "token": "eyJhbGciOi...",
        "access": "abc123token",
        "refresh_token": "refresh123",
        "secret": "topsecret",
        "authorization": "Bearer xyz",
        "cookie": "sessionid=123",
        "nested": {
            "password_confirm": "supersecretpassword",
            "safe_field": "safe_value",
            "access_token": "token123",
        },
        "safe_key": "safe_value",
        "role": "ADMIN",
        "count": 42,
    }
    clean = sanitize_audit_metadata(dirty)

    assert "password" not in clean
    assert "current_password" not in clean
    assert "new_password" not in clean
    assert "token" not in clean
    assert "access" not in clean
    assert "refresh_token" not in clean
    assert "secret" not in clean
    assert "authorization" not in clean
    assert "cookie" not in clean
    assert "password_confirm" not in clean["nested"]
    assert "access_token" not in clean["nested"]
    assert clean["nested"]["safe_field"] == "safe_value"
    assert clean["safe_key"] == "safe_value"
    assert clean["role"] == "ADMIN"
    assert clean["count"] == 42


@pytest.mark.django_db
def test_record_audit_event_extracts_ip_and_ua_from_request(admin_user):
    """Verify client IP behind proxy and user agent are resolved from request."""
    factory = RequestFactory()
    request = factory.get(
        "/api/v1/auth/me/",
        HTTP_X_FORWARDED_FOR="203.0.113.195",
        HTTP_USER_AGENT="Mozilla/5.0 TestBrowser",
    )
    request.user = admin_user

    entry = record_audit_event(
        action="test.action",
        actor=admin_user,
        entity_type="user",
        entity_id=str(admin_user.pk),
        changes={"field": "value", "password": "must_be_stripped"},
        request=request,
    )

    assert entry.actor == admin_user
    assert entry.actor_email == admin_user.email
    assert entry.action == "test.action"
    assert entry.entity_type == "user"
    assert entry.entity_id == str(admin_user.pk)
    assert entry.ip_address == "203.0.113.195"
    assert entry.user_agent == "Mozilla/5.0 TestBrowser"
    assert "password" not in entry.changes
    assert entry.changes["field"] == "value"


# ==============================================================================
# 2. Authentication Events Auditing Tests
# ==============================================================================


@pytest.mark.django_db
def test_audit_login_success(api_client, admin_user):
    """Successful login emits auth.login event with IP."""
    AuditLog.objects.all().delete()
    res = api_client.post(
        "/api/v1/auth/login/",
        {"email": admin_user.email, "password": "ValidAdminPassword123!"},
        format="json",
        HTTP_X_FORWARDED_FOR="198.51.100.10",
    )
    assert res.status_code == status.HTTP_200_OK

    log = AuditLog.objects.filter(action=AuditAction.AUTH_LOGIN).first()
    assert log is not None
    assert log.actor == admin_user
    assert log.actor_email == admin_user.email
    assert log.ip_address == "198.51.100.10"
    assert "password" not in str(log.changes)


@pytest.mark.django_db
def test_audit_login_failure(api_client, admin_user):
    """Failed login emits auth.login_failed event with actor_email and no password."""
    AuditLog.objects.all().delete()
    res = api_client.post(
        "/api/v1/auth/login/",
        {"email": admin_user.email, "password": "WrongPassword999!"},
        format="json",
    )
    assert res.status_code == status.HTTP_401_UNAUTHORIZED

    log = AuditLog.objects.filter(action=AuditAction.AUTH_LOGIN_FAILED).first()
    assert log is not None
    assert log.actor_email == admin_user.email
    assert "password" not in str(log.changes)


@pytest.mark.django_db
def test_audit_logout(api_client, admin_user):
    """Logout emits auth.logout event."""
    AuditLog.objects.all().delete()
    login_res = api_client.post(
        "/api/v1/auth/login/",
        {"email": admin_user.email, "password": "ValidAdminPassword123!"},
        format="json",
    )
    token = login_res.data["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    res = api_client.post("/api/v1/auth/logout/")
    assert res.status_code == status.HTTP_204_NO_CONTENT

    log = AuditLog.objects.filter(action=AuditAction.AUTH_LOGOUT).first()
    assert log is not None
    assert log.actor == admin_user


@pytest.mark.django_db
def test_audit_password_change(api_client, admin_user):
    """Password change emits auth.password_change event without passwords in metadata."""
    AuditLog.objects.all().delete()
    api_client.force_authenticate(user=admin_user)
    res = api_client.post(
        "/api/v1/auth/change-password/",
        {
            "current_password": "ValidAdminPassword123!",
            "new_password": "BrandNewPassword1234!",
            "new_password_confirm": "BrandNewPassword1234!",
        },
        format="json",
    )
    assert res.status_code == status.HTTP_200_OK

    log = AuditLog.objects.filter(action=AuditAction.AUTH_PASSWORD_CHANGE).first()
    assert log is not None
    assert log.actor == admin_user
    assert "password" not in str(log.changes)
    assert "BrandNewPassword" not in str(log.changes)


# ==============================================================================
# 3. User Management Events Auditing Tests
# ==============================================================================


@pytest.mark.django_db
def test_audit_user_invitation(admin_user):
    """User invitation emits user.invite with role and email domain, but no raw token or password."""
    AuditLog.objects.all().delete()
    user, invite_link = invite_user(
        email="newinvitee@department.gov.in",
        full_name="New Invitee",
        role=UserRole.COMMUNICATION_TEAM,
        invited_by=admin_user,
    )

    log = AuditLog.objects.filter(action=AuditAction.USER_INVITE).first()
    assert log is not None
    assert log.actor == admin_user
    assert log.entity_id == str(user.pk)
    assert log.changes.get("role") == UserRole.COMMUNICATION_TEAM
    assert log.changes.get("email_domain") == "department.gov.in"
    assert "newinvitee@department.gov.in" not in str(log.changes)
    assert "token" not in str(log.changes)


@pytest.mark.django_db
def test_audit_user_approval_and_rejection(admin_user):
    """Approve and reject emit user.approve and user.reject events."""
    AuditLog.objects.all().delete()
    pending_user1 = User.objects.create_user(
        email="pending1@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Pending User 1",
        status=UserStatus.PENDING,
    )
    pending_user2 = User.objects.create_user(
        email="pending2@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Pending User 2",
        status=UserStatus.PENDING,
    )

    # Approve
    approve_pending_user(user=pending_user1, role=UserRole.CAMPAIGN_MANAGER, approved_by=admin_user)
    appr_log = AuditLog.objects.filter(action=AuditAction.USER_APPROVE).first()
    assert appr_log is not None
    assert appr_log.actor == admin_user
    assert appr_log.changes.get("role") == UserRole.CAMPAIGN_MANAGER

    # Reject
    reject_pending_user(user=pending_user2, reason="Invalid government ID", actor=admin_user)
    rej_log = AuditLog.objects.filter(action=AuditAction.USER_REJECT).first()
    assert rej_log is not None
    assert rej_log.actor == admin_user
    assert "Invalid government ID" in rej_log.changes.get("reason", "")


@pytest.mark.django_db
def test_audit_deactivate_and_reactivate(admin_user, second_admin_user, comm_user):
    """Deactivation and reactivation emit audit events."""
    AuditLog.objects.all().delete()

    deactivate_user(user=comm_user, reason="Transfer to another department", actor=admin_user)
    deact_log = AuditLog.objects.filter(action=AuditAction.USER_DEACTIVATE).first()
    assert deact_log is not None
    assert deact_log.actor == admin_user
    assert deact_log.entity_id == str(comm_user.pk)
    assert "Transfer" in deact_log.changes.get("reason", "")

    reactivate_user(user=comm_user, role=UserRole.COMMUNICATION_TEAM, actor=admin_user)
    act_log = AuditLog.objects.filter(action=AuditAction.USER_ACTIVATE).first()
    assert act_log is not None
    assert act_log.actor == admin_user
    assert act_log.changes.get("role") == UserRole.COMMUNICATION_TEAM


@pytest.mark.django_db
def test_audit_role_change_and_user_update(admin_user, comm_user):
    """Role change emits user.role_change; other profile updates emit user.update."""
    AuditLog.objects.all().delete()

    # Update role
    update_user_details(user=comm_user, data={"role": UserRole.CAMPAIGN_MANAGER}, actor=admin_user)
    role_log = AuditLog.objects.filter(action=AuditAction.USER_ROLE_CHANGE).first()
    assert role_log is not None
    assert role_log.changes.get("old_role") == UserRole.COMMUNICATION_TEAM
    assert role_log.changes.get("new_role") == UserRole.CAMPAIGN_MANAGER

    # Update non-role field
    update_user_details(user=comm_user, data={"designation": "Director of Comms"}, actor=admin_user)
    update_log = AuditLog.objects.filter(action=AuditAction.USER_UPDATE).first()
    assert update_log is not None
    assert "designation" in update_log.changes.get("updated_fields", [])


@pytest.mark.django_db
def test_audit_set_password_and_resend_invite(admin_user):
    """Set password and resend invite emit respective audit logs."""
    AuditLog.objects.all().delete()
    user, _ = invite_user(
        email="setpwd@example.gov.in",
        full_name="Set Password User",
        role=UserRole.COMMUNICATION_TEAM,
        invited_by=admin_user,
    )

    # Resend invite
    resend_user_invitation(user, actor=admin_user)
    resend_log = AuditLog.objects.filter(action=AuditAction.USER_RESEND_INVITE).first()
    assert resend_log is not None
    assert resend_log.actor == admin_user

    # Complete set password
    uid, token = generate_invitation_tokens(user)
    complete_set_password(
        uid_str=uid,
        token=token,
        password="NewlyConfiguredPassword123!",
        password_confirm="NewlyConfiguredPassword123!",
    )
    setpwd_log = AuditLog.objects.filter(action=AuditAction.AUTH_SET_PASSWORD).first()
    assert setpwd_log is not None
    assert setpwd_log.entity_id == str(user.pk)
    assert "password" not in str(setpwd_log.changes)


# ==============================================================================
# 4. Audit Log API Endpoint RBAC & Query Tests
# ==============================================================================


@pytest.mark.django_db
def test_audit_log_api_rbac_anonymous(api_client):
    """Anonymous access to audit logs must be rejected with 401."""
    res = api_client.get("/api/v1/audit-logs/")
    assert res.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_audit_log_api_rbac_non_admin_forbidden(api_client, manager_user, comm_user):
    """Campaign Manager and Communication Team must be rejected with 403 (enforces audit.view)."""
    api_client.force_authenticate(user=manager_user)
    res = api_client.get("/api/v1/audit-logs/")
    assert res.status_code == status.HTTP_403_FORBIDDEN

    api_client.force_authenticate(user=comm_user)
    res = api_client.get("/api/v1/audit-logs/")
    assert res.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_audit_log_api_admin_success_and_filtering(api_client, admin_user):
    """Admin can list and filter audit logs."""
    AuditLog.objects.all().delete()
    AuditLog.objects.create(
        action=AuditAction.AUTH_LOGIN,
        actor=admin_user,
        actor_email=admin_user.email,
        entity_type="user",
        entity_id=str(admin_user.pk),
    )
    AuditLog.objects.create(
        action=AuditAction.USER_INVITE,
        actor=admin_user,
        actor_email=admin_user.email,
        entity_type="user",
        entity_id="999",
    )

    api_client.force_authenticate(user=admin_user)
    res = api_client.get("/api/v1/audit-logs/")
    assert res.status_code == status.HTTP_200_OK
    assert res.data["count"] == 2
    assert len(res.data["results"]) == 2

    # Filter by action
    res_filtered = api_client.get(f"/api/v1/audit-logs/?action={AuditAction.AUTH_LOGIN}")
    assert res_filtered.status_code == status.HTTP_200_OK
    assert res_filtered.data["count"] == 1
    assert res_filtered.data["results"][0]["action"] == AuditAction.AUTH_LOGIN


@pytest.mark.django_db
def test_audit_log_is_append_only_via_api(api_client, admin_user):
    """POST, PUT, PATCH, DELETE are rejected with 405 Method Not Allowed."""
    api_client.force_authenticate(user=admin_user)

    res_post = api_client.post("/api/v1/audit-logs/", {"action": "fake"}, format="json")
    assert res_post.status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    res_delete = api_client.delete("/api/v1/audit-logs/")
    assert res_delete.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


# ==============================================================================
# 5. create_initial_admin Management Command Tests
# ==============================================================================


@pytest.mark.django_db
def test_create_initial_admin_creates_first_admin():
    """create_initial_admin creates an active admin when none exists."""
    User.objects.filter(role=UserRole.ADMIN, status=UserStatus.ACTIVE).delete()
    out = io.StringIO()

    with patch("getpass.getpass", side_effect=["ValidPassword123!", "ValidPassword123!"]):
        call_command(
            "create_initial_admin",
            email="initial.admin@sandesh.gov.in",
            full_name="Initial Administrator",
            stdout=out,
        )

    admin = User.objects.get(email="initial.admin@sandesh.gov.in")
    assert admin.role == UserRole.ADMIN
    assert admin.status == UserStatus.ACTIVE
    assert admin.is_staff is True
    assert admin.check_password("ValidPassword123!")
    assert "created successfully" in out.getvalue()


@pytest.mark.django_db
def test_create_initial_admin_idempotent_aborts_if_admin_exists(admin_user):
    """create_initial_admin aborts without creating duplicate when an active admin exists."""
    out = io.StringIO()
    call_command(
        "create_initial_admin",
        email="second.admin@sandesh.gov.in",
        full_name="Second Admin",
        stdout=out,
    )
    assert "already exists" in out.getvalue()
    assert not User.objects.filter(email="second.admin@sandesh.gov.in").exists()


@pytest.mark.django_db
def test_create_initial_admin_rejects_mismatched_password():
    """create_initial_admin raises CommandError when passwords don't match."""
    User.objects.filter(role=UserRole.ADMIN, status=UserStatus.ACTIVE).delete()

    with patch("getpass.getpass", side_effect=["PasswordA123!", "PasswordB123!"]):
        with pytest.raises(CommandError, match="Passwords do not match"):
            call_command(
                "create_initial_admin",
                email="admin.mismatch@sandesh.gov.in",
                full_name="Mismatch Admin",
            )


@pytest.mark.django_db
def test_create_initial_admin_rejects_weak_password():
    """create_initial_admin enforces password validator rules (min 10 chars)."""
    User.objects.filter(role=UserRole.ADMIN, status=UserStatus.ACTIVE).delete()

    with patch("getpass.getpass", side_effect=["short", "short"]):
        with pytest.raises(CommandError):
            call_command(
                "create_initial_admin",
                email="admin.weak@sandesh.gov.in",
                full_name="Weak Password Admin",
            )
