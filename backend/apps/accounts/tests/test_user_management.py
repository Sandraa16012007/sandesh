"""
Administrator user management test suite for SANDESH.
Implements test specifications for PRD Sections 6.1-6.4, 7.1, 8.2, 9.2, and 10.4:
- Server-side pagination, search, and filtering (role, status)
- Retrieve user details
- Invite user flow with secure one-time tokens and email dispatch
- One-time token use via set-password and token invalidation
- Approve pending registration with role assignment and email notification
- Reject pending registration (PENDING -> DEACTIVATED)
- Update user profile and role
- Self-protection (cannot deactivate self, cannot change own role)
- Last-admin protection (cannot deactivate or demote last active admin)
- Deactivation with refresh token invalidation and immediate next-request block
- Reactivation (DEACTIVATED -> ACTIVE)
- Resend invitation (INVITED only) and trigger password reset
- RBAC enforcement: non-admins and anonymous users receive 401/403
"""
import pytest
from django.core import mail
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.user_services import generate_invitation_tokens


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        email="admin@sandesh.gov.in",
        password="ValidAdminPassword123!",
        full_name="Administrator User",
        status=UserStatus.ACTIVE,
        role=UserRole.ADMIN,
        designation="System Admin",
    )


@pytest.fixture
def second_admin_user(db):
    return User.objects.create_user(
        email="admin2@sandesh.gov.in",
        password="ValidAdminPassword123!",
        full_name="Second Administrator",
        status=UserStatus.ACTIVE,
        role=UserRole.ADMIN,
        designation="Co-Admin",
    )


@pytest.fixture
def manager_user(db):
    return User.objects.create_user(
        email="manager@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Campaign Manager User",
        status=UserStatus.ACTIVE,
        role=UserRole.CAMPAIGN_MANAGER,
        designation="Campaign Director",
    )


@pytest.fixture
def comm_user(db):
    return User.objects.create_user(
        email="comm@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Communication Team User",
        status=UserStatus.ACTIVE,
        role=UserRole.COMMUNICATION_TEAM,
        designation="Content Drafter",
    )


@pytest.fixture
def pending_user(db):
    return User.objects.create_user(
        email="pending@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Pending Registrant",
        status=UserStatus.PENDING,
        role=None,
    )


@pytest.fixture
def invited_user(db, admin_user):
    user = User(
        email="invited@sandesh.gov.in",
        full_name="Invited Person",
        status=UserStatus.INVITED,
        role=UserRole.COMMUNICATION_TEAM,
        invited_by=admin_user,
    )
    user.set_unusable_password()
    user.save()
    return user


@pytest.fixture
def deactivated_user(db):
    return User.objects.create_user(
        email="deactivated@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Deactivated Staff",
        status=UserStatus.DEACTIVATED,
        role=UserRole.COMMUNICATION_TEAM,
        deactivation_reason="Left department",
    )


# ---------------------------------------------------------------------------
# 1. User Listing: Pagination, Search, Filters
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_user_list_pagination(api_client, admin_user):
    # Create 24 additional users (total 25 with admin)
    for i in range(24):
        User.objects.create_user(
            email=f"user{i:02d}@sandesh.gov.in",
            password="ValidPassword123!",
            full_name=f"Bulk User {i:02d}",
            status=UserStatus.ACTIVE,
            role=UserRole.COMMUNICATION_TEAM,
        )

    api_client.force_authenticate(user=admin_user)

    # Page 1 default (page_size=20)
    res = api_client.get("/api/v1/users")
    assert res.status_code == status.HTTP_200_OK
    assert res.data["count"] == 25
    assert len(res.data["results"]) == 20
    assert res.data["next"] is not None
    assert res.data["previous"] is None

    # Page 2
    res_p2 = api_client.get("/api/v1/users?page=2")
    assert res_p2.status_code == status.HTTP_200_OK
    assert len(res_p2.data["results"]) == 5

    # Custom page_size
    res_custom = api_client.get("/api/v1/users?page_size=10")
    assert res_custom.status_code == status.HTTP_200_OK
    assert len(res_custom.data["results"]) == 10


@pytest.mark.django_db
def test_user_list_search_and_filters(api_client, admin_user, manager_user, pending_user, deactivated_user):
    api_client.force_authenticate(user=admin_user)

    # Filter by role
    res_role = api_client.get("/api/v1/users?role=CAMPAIGN_MANAGER")
    assert res_role.status_code == status.HTTP_200_OK
    assert all(u["role"] == "CAMPAIGN_MANAGER" for u in res_role.data["results"])

    # Filter by status
    res_status = api_client.get("/api/v1/users?status=PENDING")
    assert res_status.status_code == status.HTTP_200_OK
    assert len(res_status.data["results"]) == 1
    assert res_status.data["results"][0]["email"] == "pending@sandesh.gov.in"

    # Search by full name
    res_search = api_client.get("/api/v1/users?search=Manager")
    assert res_search.status_code == status.HTTP_200_OK
    emails = [u["email"] for u in res_search.data["results"]]
    assert "manager@sandesh.gov.in" in emails

    # Search by email
    res_search_email = api_client.get("/api/v1/users?search=deactivated@")
    assert res_search_email.status_code == status.HTTP_200_OK
    assert len(res_search_email.data["results"]) == 1
    assert res_search_email.data["results"][0]["email"] == "deactivated@sandesh.gov.in"


# ---------------------------------------------------------------------------
# 2. User Detail & Update
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_user_detail_retrieve(api_client, admin_user, manager_user):
    api_client.force_authenticate(user=admin_user)

    res = api_client.get(f"/api/v1/users/{manager_user.id}")
    assert res.status_code == status.HTTP_200_OK
    assert res.data["id"] == manager_user.id
    assert res.data["email"] == manager_user.email
    assert res.data["role"] == "CAMPAIGN_MANAGER"
    assert "permissions" in res.data
    assert "campaigns.manage" in res.data["permissions"]

    # 404 for non-existent
    res_404 = api_client.get("/api/v1/users/99999")
    assert res_404.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_user_update_profile_and_role(api_client, admin_user, comm_user):
    api_client.force_authenticate(user=admin_user)

    payload = {
        "full_name": "Updated Content Author",
        "phone": "+919876543210",
        "designation": "Lead Writer",
        "role": "CAMPAIGN_MANAGER",
    }
    res = api_client.patch(f"/api/v1/users/{comm_user.id}", payload, format="json")
    assert res.status_code == status.HTTP_200_OK
    assert res.data["full_name"] == "Updated Content Author"
    assert res.data["role"] == "CAMPAIGN_MANAGER"
    assert res.data["phone"] == "+919876543210"

    comm_user.refresh_from_db()
    assert comm_user.full_name == "Updated Content Author"
    assert comm_user.role == "CAMPAIGN_MANAGER"


# ---------------------------------------------------------------------------
# 3. Invitation Creation, Token Generation & One-Time Token Usage
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_invite_user_success(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    mail.outbox.clear()

    payload = {
        "email": "dr.patel@sandesh.gov.in",
        "full_name": "Dr. Aarav Patel",
        "role": "CAMPAIGN_MANAGER",
        "phone": "+919876543219",
        "designation": "District Health Officer",
    }
    res = api_client.post("/api/v1/users", payload, format="json")
    assert res.status_code == status.HTTP_201_CREATED
    assert res.data["status"] == "INVITED"
    assert res.data["role"] == "CAMPAIGN_MANAGER"
    assert res.data["email"] == "dr.patel@sandesh.gov.in"

    # Verify user in database
    new_user = User.objects.get(email="dr.patel@sandesh.gov.in")
    assert new_user.status == UserStatus.INVITED
    assert new_user.has_usable_password() is False
    assert new_user.invited_by == admin_user

    # Verify invitation email dispatched
    assert len(mail.outbox) == 1
    assert "invited to join SANDESH" in mail.outbox[0].subject
    assert mail.outbox[0].to == ["dr.patel@sandesh.gov.in"]
    assert "/set-password?uid=" in mail.outbox[0].body


@pytest.mark.django_db
def test_invite_user_validation_duplicate_and_invalid_role(api_client, admin_user, manager_user):
    api_client.force_authenticate(user=admin_user)

    # Duplicate email
    res_dup = api_client.post(
        "/api/v1/users",
        {"email": manager_user.email, "full_name": "Duplicate", "role": "COMMUNICATION_TEAM"},
        format="json",
    )
    assert res_dup.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in res_dup.data["error"]["details"]

    # Invalid role
    res_role = api_client.post(
        "/api/v1/users",
        {"email": "invalid.role@sandesh.gov.in", "full_name": "Test", "role": "SUPER_ADMIN"},
        format="json",
    )
    assert res_role.status_code == status.HTTP_400_BAD_REQUEST
    assert "role" in res_role.data["error"]["details"]


@pytest.mark.django_db
def test_set_password_one_time_token_use(api_client, admin_user, invited_user):
    # Generate token for invited user
    uid, token = generate_invitation_tokens(invited_user)

    # First attempt: successfully set password
    set_payload = {
        "uid": uid,
        "token": token,
        "password": "NewStrongPassword123!",
        "password_confirm": "NewStrongPassword123!",
    }
    res = api_client.post("/api/v1/auth/set-password", set_payload, format="json")
    assert res.status_code == status.HTTP_200_OK

    invited_user.refresh_from_db()
    assert invited_user.status == UserStatus.ACTIVE
    assert invited_user.check_password("NewStrongPassword123!") is True

    # User can now log in
    login_res = api_client.post(
        "/api/v1/auth/login",
        {"email": invited_user.email, "password": "NewStrongPassword123!"},
        format="json",
    )
    assert login_res.status_code == status.HTTP_200_OK
    assert "access" in login_res.data

    # Second attempt with the exact same token: must fail (one-time token)
    res_reuse = api_client.post("/api/v1/auth/set-password", set_payload, format="json")
    assert res_reuse.status_code == status.HTTP_400_BAD_REQUEST
    assert "token" in res_reuse.data["error"]["details"]


# ---------------------------------------------------------------------------
# 4. Approval and Rejection of Pending Registrations
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_approve_pending_user(api_client, admin_user, pending_user):
    api_client.force_authenticate(user=admin_user)
    mail.outbox.clear()

    res = api_client.post(
        f"/api/v1/users/{pending_user.id}/approve",
        {"role": "COMMUNICATION_TEAM"},
        format="json",
    )
    assert res.status_code == status.HTTP_200_OK
    assert res.data["status"] == "ACTIVE"
    assert res.data["role"] == "COMMUNICATION_TEAM"

    pending_user.refresh_from_db()
    assert pending_user.status == UserStatus.ACTIVE
    assert pending_user.role == UserRole.COMMUNICATION_TEAM
    assert pending_user.approved_by == admin_user
    assert pending_user.approved_at is not None

    # Notification email sent
    assert len(mail.outbox) == 1
    assert "approved" in mail.outbox[0].subject


@pytest.mark.django_db
def test_approve_non_pending_user_fails(api_client, admin_user, manager_user):
    api_client.force_authenticate(user=admin_user)

    res = api_client.post(
        f"/api/v1/users/{manager_user.id}/approve",
        {"role": "ADMIN"},
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_reject_pending_user(api_client, admin_user, pending_user):
    api_client.force_authenticate(user=admin_user)

    res = api_client.post(
        f"/api/v1/users/{pending_user.id}/reject",
        {"reason": "Not an authorised officer."},
        format="json",
    )
    assert res.status_code == status.HTTP_200_OK
    assert res.data["status"] == "DEACTIVATED"
    assert res.data["deactivation_reason"] == "Not an authorised officer."

    pending_user.refresh_from_db()
    assert pending_user.status == UserStatus.DEACTIVATED
    assert pending_user.deactivation_reason == "Not an authorised officer."


# ---------------------------------------------------------------------------
# 5. Self-Protection & Last-Admin Protection Guards (PRD 6.2)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_self_protection_cannot_deactivate_self(api_client, admin_user, second_admin_user):
    api_client.force_authenticate(user=admin_user)

    res = api_client.post(
        f"/api/v1/users/{admin_user.id}/deactivate",
        {"reason": "Self deactivation attempt"},
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "cannot deactivate their own account" in str(res.data)


@pytest.mark.django_db
def test_self_protection_cannot_change_own_role(api_client, admin_user, second_admin_user):
    api_client.force_authenticate(user=admin_user)

    res = api_client.patch(
        f"/api/v1/users/{admin_user.id}",
        {"role": "CAMPAIGN_MANAGER"},
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "cannot change their own role" in str(res.data)


@pytest.mark.django_db
def test_last_admin_protection_cannot_deactivate_last_admin(api_client, admin_user):
    # Ensure there is only 1 active admin
    assert User.objects.filter(role=UserRole.ADMIN, status=UserStatus.ACTIVE).count() == 1

    # Superuser with non-ADMIN role has users.manage permission via is_superuser
    superuser = User.objects.create_user(
        email="su_non_admin@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Super User Non Admin",
        status=UserStatus.ACTIVE,
        role=UserRole.COMMUNICATION_TEAM,
        is_superuser=True,
    )
    api_client.force_authenticate(user=superuser)

    res = api_client.post(
        f"/api/v1/users/{admin_user.id}/deactivate",
        {"reason": "Deactivate last admin"},
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "last active Administrator" in str(res.data)


@pytest.mark.django_db
def test_last_admin_protection_cannot_demote_last_admin(api_client, admin_user):
    # Only 1 active admin exists
    superuser = User.objects.create_user(
        email="su_non_admin2@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Super User Non Admin",
        status=UserStatus.ACTIVE,
        role=UserRole.COMMUNICATION_TEAM,
        is_superuser=True,
    )
    api_client.force_authenticate(user=superuser)

    res = api_client.patch(
        f"/api/v1/users/{admin_user.id}",
        {"role": "CAMPAIGN_MANAGER"},
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "last active Administrator" in str(res.data)


# ---------------------------------------------------------------------------
# 6. Deactivation with Token Invalidation & Reactivation
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_deactivation_invalidates_refresh_and_blocks_next_request(api_client, admin_user, manager_user):
    # Manager logs in and obtains tokens
    refresh = RefreshToken.for_user(manager_user)
    access_token = str(refresh.access_token)

    # Manager can access /auth/me
    manager_client = APIClient()
    manager_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    me_res = manager_client.get("/api/v1/auth/me")
    assert me_res.status_code == status.HTTP_200_OK

    # Admin deactivates manager
    api_client.force_authenticate(user=admin_user)
    deact_res = api_client.post(
        f"/api/v1/users/{manager_user.id}/deactivate",
        {"reason": "Security violation investigation"},
        format="json",
    )
    assert deact_res.status_code == status.HTTP_200_OK
    assert deact_res.data["status"] == "DEACTIVATED"

    # Manager's very next API request with their existing access token is immediately rejected with 403
    me_after_res = manager_client.get("/api/v1/auth/me")
    assert me_after_res.status_code == status.HTTP_403_FORBIDDEN
    assert me_after_res.data["error"]["code"] == "account_deactivated"

    # Refreshing token is also rejected
    refresh_res = manager_client.post("/api/v1/auth/refresh", {"refresh": str(refresh)}, format="json")
    assert refresh_res.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]


@pytest.mark.django_db
def test_reactivate_user(api_client, admin_user, deactivated_user):
    api_client.force_authenticate(user=admin_user)

    res = api_client.post(
        f"/api/v1/users/{deactivated_user.id}/activate",
        {"role": "COMMUNICATION_TEAM"},
        format="json",
    )
    assert res.status_code == status.HTTP_200_OK
    assert res.data["status"] == "ACTIVE"
    assert res.data["role"] == "COMMUNICATION_TEAM"
    assert res.data["deactivation_reason"] == ""

    deactivated_user.refresh_from_db()
    assert deactivated_user.status == UserStatus.ACTIVE


# ---------------------------------------------------------------------------
# 7. Resend Invitation and Reset Password
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_resend_invite_success_and_guard(api_client, admin_user, invited_user, comm_user):
    api_client.force_authenticate(user=admin_user)
    mail.outbox.clear()

    # Success for INVITED user
    res = api_client.post(f"/api/v1/users/{invited_user.id}/resend-invite")
    assert res.status_code == status.HTTP_200_OK
    assert len(mail.outbox) == 1

    # Failure for ACTIVE user
    res_active = api_client.post(f"/api/v1/users/{comm_user.id}/resend-invite")
    assert res_active.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_admin_trigger_password_reset(api_client, admin_user, comm_user):
    api_client.force_authenticate(user=admin_user)
    mail.outbox.clear()

    res = api_client.post(f"/api/v1/users/{comm_user.id}/reset-password")
    assert res.status_code == status.HTTP_200_OK
    assert len(mail.outbox) == 1
    assert "Reset your SANDESH password" in mail.outbox[0].subject


# ---------------------------------------------------------------------------
# 8. RBAC: Non-admin users are denied access to all user-management endpoints
# ---------------------------------------------------------------------------

@pytest.mark.django_db
@pytest.mark.parametrize("role_fixture", ["manager_user", "comm_user"])
def test_non_admin_forbidden_on_all_endpoints(request, api_client, role_fixture, admin_user):
    user = request.getfixturevalue(role_fixture)
    api_client.force_authenticate(user=user)

    endpoints = [
        ("GET", "/api/v1/users"),
        ("POST", "/api/v1/users"),
        ("GET", f"/api/v1/users/{user.id}"),
        ("PATCH", f"/api/v1/users/{user.id}"),
        ("POST", f"/api/v1/users/{user.id}/approve"),
        ("POST", f"/api/v1/users/{user.id}/reject"),
        ("POST", f"/api/v1/users/{user.id}/deactivate"),
        ("POST", f"/api/v1/users/{user.id}/activate"),
        ("POST", f"/api/v1/users/{user.id}/resend-invite"),
        ("POST", f"/api/v1/users/{user.id}/reset-password"),
    ]

    for method, path in endpoints:
        if method == "GET":
            res = api_client.get(path)
        elif method == "POST":
            res = api_client.post(path, {})
        elif method == "PATCH":
            res = api_client.patch(path, {})

        assert res.status_code == status.HTTP_403_FORBIDDEN, f"{method} {path} returned {res.status_code} for {user.role}"


@pytest.mark.django_db
def test_anonymous_forbidden_on_all_endpoints(api_client, admin_user):
    endpoints = [
        ("GET", "/api/v1/users"),
        ("POST", "/api/v1/users"),
        ("GET", f"/api/v1/users/{admin_user.id}"),
        ("PATCH", f"/api/v1/users/{admin_user.id}"),
        ("POST", f"/api/v1/users/{admin_user.id}/approve"),
        ("POST", f"/api/v1/users/{admin_user.id}/reject"),
        ("POST", f"/api/v1/users/{admin_user.id}/deactivate"),
        ("POST", f"/api/v1/users/{admin_user.id}/activate"),
        ("POST", f"/api/v1/users/{admin_user.id}/resend-invite"),
        ("POST", f"/api/v1/users/{admin_user.id}/reset-password"),
    ]

    for method, path in endpoints:
        if method == "GET":
            res = api_client.get(path)
        elif method == "POST":
            res = api_client.post(path, {})
        elif method == "PATCH":
            res = api_client.patch(path, {})

        assert res.status_code == status.HTTP_401_UNAUTHORIZED, f"{method} {path} returned {res.status_code} for anonymous"

