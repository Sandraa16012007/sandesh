"""
Role-Based Access Control (RBAC) tests for SANDESH.
Implements test specifications from PRD Section 6.4, 8.2, 10.3, and 15.1:
- Centralized permission codes verification
- Exact role-to-permission mapping from PRD Section 6.4
- Reusable DRF permission classes (deny by default)
- Profile endpoint (/api/v1/auth/me/) for all authenticated users
- Parametrized permission tests covering existing endpoints x 3 roles x anonymous access
- Immediate rejection of deactivated users even with unexpired JWT
- Dynamic role change without requiring re-login or stale tokens
- Serializer and service level contact-data masking for Communication Team
"""
import pytest
from django.urls import reverse
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.permissions import (
    ALL_PERMISSIONS,
    HasAudienceDelete,
    HasAudienceWrite,
    HasCampaignsManage,
    HasPermission,
    HasTemplatesManage,
    HasUsersManage,
    IsAdminRole,
    PermissionCode,
    ROLE_PERMISSIONS,
    get_user_permissions,
    user_has_permission,
)
from apps.core.masking import (
    ContactMaskingSerializerMixin,
    mask_contact_data,
    mask_email,
    mask_phone,
    should_mask_contact_data,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        email="admin@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Admin User",
        status=UserStatus.ACTIVE,
        role=UserRole.ADMIN,
        designation="System Administrator",
    )


@pytest.fixture
def campaign_manager_user(db):
    return User.objects.create_user(
        email="manager@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Campaign Manager User",
        status=UserStatus.ACTIVE,
        role=UserRole.CAMPAIGN_MANAGER,
        designation="Campaign Director",
    )


@pytest.fixture
def communication_team_user(db):
    return User.objects.create_user(
        email="commteam@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Communication Team User",
        status=UserStatus.ACTIVE,
        role=UserRole.COMMUNICATION_TEAM,
        designation="Content Drafter",
    )


@pytest.fixture
def deactivated_user(db):
    return User.objects.create_user(
        email="deactivated@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Deactivated User",
        status=UserStatus.DEACTIVATED,
        role=UserRole.COMMUNICATION_TEAM,
    )


@pytest.fixture
def pending_user(db):
    return User.objects.create_user(
        email="pending@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Pending User",
        status=UserStatus.PENDING,
    )


def auth_client_for(user: User) -> APIClient:
    """Helper creating an APIClient with Bearer access token for the user."""
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    access_token = str(refresh.access_token)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    return client


# ---------------------------------------------------------------------------
# 1. Permission Matrix Tests (PRD Section 6.4)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestPermissionMatrix:
    """
    Verifies that get_user_permissions and user_has_permission match
    PRD Section 6.4 role -> permission matrix exactly.
    """

    ALL_16_PERMISSIONS = [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.USERS_MANAGE,
        PermissionCode.ORG_MANAGE,
        PermissionCode.AUDIT_VIEW,
        PermissionCode.AUDIENCE_VIEW,
        PermissionCode.AUDIENCE_WRITE,
        PermissionCode.AUDIENCE_DELETE,
        PermissionCode.AUDIENCE_IMPORT,
        PermissionCode.SEGMENTS_VIEW,
        PermissionCode.SEGMENTS_WRITE,
        PermissionCode.CAMPAIGNS_VIEW,
        PermissionCode.CAMPAIGNS_CREATE,
        PermissionCode.CAMPAIGNS_MANAGE,
        PermissionCode.TEMPLATES_VIEW,
        PermissionCode.TEMPLATES_WRITE,
        PermissionCode.TEMPLATES_MANAGE,
    ]

    EXPECTED_MATRIX = {
        UserRole.ADMIN: {
            PermissionCode.DASHBOARD_VIEW: True,
            PermissionCode.USERS_MANAGE: True,
            PermissionCode.ORG_MANAGE: True,
            PermissionCode.AUDIT_VIEW: True,
            PermissionCode.AUDIENCE_VIEW: True,
            PermissionCode.AUDIENCE_WRITE: True,
            PermissionCode.AUDIENCE_DELETE: True,
            PermissionCode.AUDIENCE_IMPORT: True,
            PermissionCode.SEGMENTS_VIEW: True,
            PermissionCode.SEGMENTS_WRITE: True,
            PermissionCode.CAMPAIGNS_VIEW: True,
            PermissionCode.CAMPAIGNS_CREATE: True,
            PermissionCode.CAMPAIGNS_MANAGE: True,
            PermissionCode.TEMPLATES_VIEW: True,
            PermissionCode.TEMPLATES_WRITE: True,
            PermissionCode.TEMPLATES_MANAGE: True,
        },
        UserRole.CAMPAIGN_MANAGER: {
            PermissionCode.DASHBOARD_VIEW: True,
            PermissionCode.USERS_MANAGE: False,
            PermissionCode.ORG_MANAGE: False,
            PermissionCode.AUDIT_VIEW: False,
            PermissionCode.AUDIENCE_VIEW: True,
            PermissionCode.AUDIENCE_WRITE: True,
            PermissionCode.AUDIENCE_DELETE: False,
            PermissionCode.AUDIENCE_IMPORT: False,
            PermissionCode.SEGMENTS_VIEW: True,
            PermissionCode.SEGMENTS_WRITE: True,
            PermissionCode.CAMPAIGNS_VIEW: True,
            PermissionCode.CAMPAIGNS_CREATE: True,
            PermissionCode.CAMPAIGNS_MANAGE: True,
            PermissionCode.TEMPLATES_VIEW: True,
            PermissionCode.TEMPLATES_WRITE: True,
            PermissionCode.TEMPLATES_MANAGE: True,
        },
        UserRole.COMMUNICATION_TEAM: {
            PermissionCode.DASHBOARD_VIEW: True,
            PermissionCode.USERS_MANAGE: False,
            PermissionCode.ORG_MANAGE: False,
            PermissionCode.AUDIT_VIEW: False,
            PermissionCode.AUDIENCE_VIEW: True,
            PermissionCode.AUDIENCE_WRITE: False,
            PermissionCode.AUDIENCE_DELETE: False,
            PermissionCode.AUDIENCE_IMPORT: False,
            PermissionCode.SEGMENTS_VIEW: True,
            PermissionCode.SEGMENTS_WRITE: False,
            PermissionCode.CAMPAIGNS_VIEW: True,
            PermissionCode.CAMPAIGNS_CREATE: True,
            PermissionCode.CAMPAIGNS_MANAGE: False,
            PermissionCode.TEMPLATES_VIEW: True,
            PermissionCode.TEMPLATES_WRITE: True,
            PermissionCode.TEMPLATES_MANAGE: False,
        },
    }

    @pytest.mark.parametrize("role", [
        UserRole.ADMIN,
        UserRole.CAMPAIGN_MANAGER,
        UserRole.COMMUNICATION_TEAM,
    ])
    def test_permission_count_per_role(self, role):
        expected_count = {
            UserRole.ADMIN: 16,
            UserRole.CAMPAIGN_MANAGER: 11,
            UserRole.COMMUNICATION_TEAM: 7,
        }[role]
        assert len(ROLE_PERMISSIONS[role]) == expected_count

    @pytest.mark.parametrize("permission_code", ALL_16_PERMISSIONS)
    @pytest.mark.parametrize("role", [
        UserRole.ADMIN,
        UserRole.CAMPAIGN_MANAGER,
        UserRole.COMMUNICATION_TEAM,
    ])
    def test_role_permission_matrix(self, db, role, permission_code):
        user = User.objects.create_user(
            email=f"perm_{role}_{permission_code.replace('.', '_')}@sandesh.gov.in",
            password="ValidPassword123!",
            full_name="Matrix Test User",
            status=UserStatus.ACTIVE,
            role=role,
        )
        expected = self.EXPECTED_MATRIX[role][permission_code]
        assert user_has_permission(user, permission_code) is expected
        if expected:
            assert permission_code in get_user_permissions(user)
        else:
            assert permission_code not in get_user_permissions(user)

    def test_superuser_gets_all_permissions(self, db):
        user = User.objects.create_superuser(
            email="super@sandesh.gov.in",
            password="ValidPassword123!",
            full_name="Superuser",
        )
        perms = get_user_permissions(user)
        assert set(perms) == ALL_PERMISSIONS
        for perm in self.ALL_16_PERMISSIONS:
            assert user_has_permission(user, perm) is True

    def test_inactive_and_none_user_permissions(self, db, deactivated_user, pending_user):
        assert get_user_permissions(None) == []
        assert user_has_permission(None, PermissionCode.DASHBOARD_VIEW) is False

        assert get_user_permissions(deactivated_user) == []
        assert user_has_permission(deactivated_user, PermissionCode.DASHBOARD_VIEW) is False

        assert get_user_permissions(pending_user) == []
        assert user_has_permission(pending_user, PermissionCode.DASHBOARD_VIEW) is False


# ---------------------------------------------------------------------------
# 2. Existing Protected Endpoints Tests (Parametrized over Roles & Anonymous)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestExistingProtectedEndpoints:
    """
    Parametrized permission tests covering every existing protected endpoint
    x all three roles x anonymous access x deactivated access.
    """

    @pytest.mark.parametrize("role_fixture, expected_status", [
        ("admin_user", status.HTTP_200_OK),
        ("campaign_manager_user", status.HTTP_200_OK),
        ("communication_team_user", status.HTTP_200_OK),
    ])
    def test_get_auth_me_for_all_active_roles(self, request, role_fixture, expected_status):
        user = request.getfixturevalue(role_fixture)
        client = auth_client_for(user)
        url = reverse("accounts:me")

        response = client.get(url)
        assert response.status_code == expected_status
        data = response.data
        assert data["id"] == user.id
        assert data["email"] == user.email
        assert data["full_name"] == user.full_name
        assert data["role"] == user.role
        assert data["status"] == UserStatus.ACTIVE
        assert isinstance(data["permissions"], list)
        assert len(data["permissions"]) == len(ROLE_PERMISSIONS[user.role])

    def test_get_auth_me_anonymous_denied(self):
        client = APIClient()
        url = reverse("accounts:me")
        response = client.get(url)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["error"]["code"] == "not_authenticated"

    @pytest.mark.parametrize("role_fixture", [
        "admin_user",
        "campaign_manager_user",
        "communication_team_user",
    ])
    def test_patch_auth_me_updates_own_profile(self, request, role_fixture):
        user = request.getfixturevalue(role_fixture)
        client = auth_client_for(user)
        url = reverse("accounts:me")

        payload = {
            "full_name": "Updated Name",
            "phone": "+919876543210",
            "designation": "Senior Officer",
            # Attempt privilege escalation
            "role": UserRole.ADMIN,
            "status": UserStatus.DEACTIVATED,
        }
        response = client.patch(url, payload, format="json")
        assert response.status_code == status.HTTP_200_OK

        user.refresh_from_db()
        assert user.full_name == "Updated Name"
        assert user.phone == "+919876543210"
        assert user.designation == "Senior Officer"
        # Escalation attempts are ignored by read-only fields
        if role_fixture != "admin_user":
            assert user.role != UserRole.ADMIN
        assert user.status == UserStatus.ACTIVE

    def test_patch_auth_me_anonymous_denied(self):
        client = APIClient()
        url = reverse("accounts:me")
        response = client.patch(url, {"full_name": "New Name"}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["error"]["code"] == "not_authenticated"

    @pytest.mark.parametrize("role_fixture, expected_status", [
        ("admin_user", status.HTTP_200_OK),
        ("campaign_manager_user", status.HTTP_200_OK),
        ("communication_team_user", status.HTTP_200_OK),
    ])
    def test_dashboard_summary_for_all_roles_with_dashboard_view(
        self, request, role_fixture, expected_status
    ):
        user = request.getfixturevalue(role_fixture)
        client = auth_client_for(user)
        url = reverse("core:dashboard-summary")

        response = client.get(url)
        assert response.status_code == expected_status
        assert "audience" in response.data
        assert "campaigns" in response.data
        assert "templates" in response.data

    def test_dashboard_summary_anonymous_denied(self):
        client = APIClient()
        url = reverse("core:dashboard-summary")
        response = client.get(url)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["error"]["code"] == "not_authenticated"


# ---------------------------------------------------------------------------
# 3. Parametrized Role Permission Class Enforcement Tests
# ---------------------------------------------------------------------------

# Sample test views protected by different PRD permissions
class DummyUsersManageView(APIView):
    permission_classes = [HasUsersManage]

    def get(self, request):
        return Response({"status": "allowed"}, status=status.HTTP_200_OK)


class DummyAudienceWriteView(APIView):
    permission_classes = [HasAudienceWrite]

    def post(self, request):
        return Response({"status": "created"}, status=status.HTTP_201_CREATED)


class DummyAudienceDeleteView(APIView):
    permission_classes = [HasAudienceDelete]

    def delete(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class DummyCampaignsManageView(APIView):
    permission_classes = [HasCampaignsManage]

    def post(self, request):
        return Response({"status": "approved"}, status=status.HTTP_200_OK)


class DummyTemplatesManageView(APIView):
    permission_classes = [HasTemplatesManage]

    def delete(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


@pytest.mark.django_db
class TestRolePermissionEnforcement:
    """
    Parametrized tests verifying 200/201 vs 401 vs 403 on views
    requiring specific PRD permissions across roles and anonymous access.
    """

    factory = APIRequestFactory()

    @pytest.mark.parametrize("role_fixture, expected_status", [
        (None, status.HTTP_401_UNAUTHORIZED),
        ("admin_user", status.HTTP_200_OK),
        ("campaign_manager_user", status.HTTP_403_FORBIDDEN),
        ("communication_team_user", status.HTTP_403_FORBIDDEN),
    ])
    def test_users_manage_permission_enforcement(self, request, role_fixture, expected_status):
        view = DummyUsersManageView.as_view()
        req = self.factory.get("/api/v1/users")
        if role_fixture:
            user = request.getfixturevalue(role_fixture)
            force_authenticate(req, user=user)
        response = view(req)
        assert response.status_code == expected_status

    @pytest.mark.parametrize("role_fixture, expected_status", [
        (None, status.HTTP_401_UNAUTHORIZED),
        ("admin_user", status.HTTP_201_CREATED),
        ("campaign_manager_user", status.HTTP_201_CREATED),
        ("communication_team_user", status.HTTP_403_FORBIDDEN),
    ])
    def test_audience_write_permission_enforcement(self, request, role_fixture, expected_status):
        view = DummyAudienceWriteView.as_view()
        req = self.factory.post("/api/v1/audience", {}, format="json")
        if role_fixture:
            user = request.getfixturevalue(role_fixture)
            force_authenticate(req, user=user)
        response = view(req)
        assert response.status_code == expected_status

    @pytest.mark.parametrize("role_fixture, expected_status", [
        (None, status.HTTP_401_UNAUTHORIZED),
        ("admin_user", status.HTTP_204_NO_CONTENT),
        ("campaign_manager_user", status.HTTP_403_FORBIDDEN),
        ("communication_team_user", status.HTTP_403_FORBIDDEN),
    ])
    def test_audience_delete_permission_enforcement(self, request, role_fixture, expected_status):
        view = DummyAudienceDeleteView.as_view()
        req = self.factory.delete("/api/v1/audience/1")
        if role_fixture:
            user = request.getfixturevalue(role_fixture)
            force_authenticate(req, user=user)
        response = view(req)
        assert response.status_code == expected_status

    @pytest.mark.parametrize("role_fixture, expected_status", [
        (None, status.HTTP_401_UNAUTHORIZED),
        ("admin_user", status.HTTP_200_OK),
        ("campaign_manager_user", status.HTTP_200_OK),
        ("communication_team_user", status.HTTP_403_FORBIDDEN),
    ])
    def test_campaigns_manage_permission_enforcement(self, request, role_fixture, expected_status):
        view = DummyCampaignsManageView.as_view()
        req = self.factory.post("/api/v1/campaigns/1/approve", {}, format="json")
        if role_fixture:
            user = request.getfixturevalue(role_fixture)
            force_authenticate(req, user=user)
        response = view(req)
        assert response.status_code == expected_status

    @pytest.mark.parametrize("role_fixture, expected_status", [
        (None, status.HTTP_401_UNAUTHORIZED),
        ("admin_user", status.HTTP_204_NO_CONTENT),
        ("campaign_manager_user", status.HTTP_204_NO_CONTENT),
        ("communication_team_user", status.HTTP_403_FORBIDDEN),
    ])
    def test_templates_manage_permission_enforcement(self, request, role_fixture, expected_status):
        view = DummyTemplatesManageView.as_view()
        req = self.factory.delete("/api/v1/templates/1")
        if role_fixture:
            user = request.getfixturevalue(role_fixture)
            force_authenticate(req, user=user)
        response = view(req)
        assert response.status_code == expected_status


# ---------------------------------------------------------------------------
# 4. Dynamic Role Change Without Token Invalidation / Stale Tokens
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestDynamicRoleChange:
    """
    Verifies that changing a user's role in the database immediately changes
    their effective permissions on subsequent API requests using the EXACT same
    unexpired JWT access token.
    """

    factory = APIRequestFactory()

    def test_dynamic_role_promotion_and_demotion(self, db, communication_team_user):
        user = communication_team_user
        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

        # 1. As COMMUNICATION_TEAM, GET /auth/me shows 7 permissions
        res1 = client.get(reverse("accounts:me"))
        assert res1.status_code == status.HTTP_200_OK
        assert len(res1.data["permissions"]) == 7
        assert PermissionCode.CAMPAIGNS_MANAGE not in res1.data["permissions"]

        # Attempt an action requiring campaigns.manage via Dummy view
        view_manage = DummyCampaignsManageView.as_view()
        req1 = self.factory.post("/dummy", HTTP_AUTHORIZATION=f"Bearer {access_token}")
        req1.user = User.objects.get(id=user.id)
        assert view_manage(req1).status_code == status.HTTP_403_FORBIDDEN

        # 2. Promote user to CAMPAIGN_MANAGER in database
        user.role = UserRole.CAMPAIGN_MANAGER
        user.save(update_fields=["role"])

        # Same access token is sent: permissions updated immediately
        res2 = client.get(reverse("accounts:me"))
        assert res2.status_code == status.HTTP_200_OK
        assert len(res2.data["permissions"]) == 11
        assert PermissionCode.CAMPAIGNS_MANAGE in res2.data["permissions"]

        req2 = self.factory.post("/dummy", HTTP_AUTHORIZATION=f"Bearer {access_token}")
        req2.user = User.objects.get(id=user.id)
        assert view_manage(req2).status_code == status.HTTP_200_OK

        # 3. Promote user to ADMIN in database
        user.role = UserRole.ADMIN
        user.save(update_fields=["role"])

        res3 = client.get(reverse("accounts:me"))
        assert res3.status_code == status.HTTP_200_OK
        assert len(res3.data["permissions"]) == 16
        assert PermissionCode.USERS_MANAGE in res3.data["permissions"]

        view_admin = DummyUsersManageView.as_view()
        req3 = self.factory.get("/dummy", HTTP_AUTHORIZATION=f"Bearer {access_token}")
        req3.user = User.objects.get(id=user.id)
        assert view_admin(req3).status_code == status.HTTP_200_OK

        # 4. Demote back to COMMUNICATION_TEAM: immediately loses users.manage
        user.role = UserRole.COMMUNICATION_TEAM
        user.save(update_fields=["role"])

        res4 = client.get(reverse("accounts:me"))
        assert res4.status_code == status.HTTP_200_OK
        assert len(res4.data["permissions"]) == 7
        assert PermissionCode.USERS_MANAGE not in res4.data["permissions"]

        req4 = self.factory.get("/dummy", HTTP_AUTHORIZATION=f"Bearer {access_token}")
        req4.user = User.objects.get(id=user.id)
        assert view_admin(req4).status_code == status.HTTP_403_FORBIDDEN


# ---------------------------------------------------------------------------
# 5. Immediate Deactivated User Rejection (Requirement 7)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestDeactivatedUserImmediateRejection:
    """
    Ensures a deactivated user is rejected immediately on their next API request,
    even if their JWT has not expired.
    """

    def test_deactivated_user_with_unexpired_jwt_rejected_on_api_call(self, db, admin_user):
        # 1. User gets valid tokens
        refresh = RefreshToken.for_user(admin_user)
        access_token = str(refresh.access_token)

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

        # Active user succeeds
        res_before = client.get(reverse("accounts:me"))
        assert res_before.status_code == status.HTTP_200_OK

        # 2. Administrator deactivates the user
        admin_user.status = UserStatus.DEACTIVATED
        admin_user.save(update_fields=["status"])

        # 3. Next request with the SAME valid unexpired JWT must be rejected immediately
        res_after = client.get(reverse("accounts:me"))
        assert res_after.status_code == status.HTTP_403_FORBIDDEN
        assert res_after.data["error"]["code"] == "account_deactivated"
        assert "deactivated" in res_after.data["error"]["message"].lower()

        # Same immediate rejection on other endpoints like dashboard
        res_dashboard = client.get(reverse("core:dashboard-summary"))
        assert res_dashboard.status_code == status.HTTP_403_FORBIDDEN
        assert res_dashboard.data["error"]["code"] == "account_deactivated"

    def test_pending_user_with_token_rejected_immediately(self, db, admin_user):
        refresh = RefreshToken.for_user(admin_user)
        access_token = str(refresh.access_token)

        # Transition user to PENDING
        admin_user.status = UserStatus.PENDING
        admin_user.save(update_fields=["status"])

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

        res = client.get(reverse("accounts:me"))
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert res.data["error"]["code"] == "account_pending"


# ---------------------------------------------------------------------------
# 6. Contact Data Masking Tests (Requirement 6, PRD Section 6.4 & 10.7)
# ---------------------------------------------------------------------------

class SampleAudienceSerializer(ContactMaskingSerializerMixin, serializers.Serializer):
    """Test serializer mirroring an audience member record."""

    id = serializers.IntegerField()
    full_name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField()
    preferred_language = serializers.CharField()


@pytest.mark.django_db
class TestContactDataMasking:
    """
    Tests contact-data masking at serializer and service level for
    COMMUNICATION_TEAM vs ADMIN and CAMPAIGN_MANAGER.
    """

    def test_mask_email_function(self):
        assert mask_email("alice@example.org") == "a***@example.org"
        assert mask_email("rahul.sharma@sandesh.gov.in") == "r***@sandesh.gov.in"
        assert mask_email("z@test.com") == "z***@test.com"
        assert mask_email("") == ""
        assert mask_email(None) is None

    def test_mask_phone_function(self):
        assert mask_phone("+919876543210") == "+91 98******10"
        assert mask_phone("9876543210") == "98******10"
        assert mask_phone("+91 9876543210") == "+91 98******10"
        assert mask_phone("+918012345678") == "+91 80******78"
        assert mask_phone("12") == "***"
        assert mask_phone(None) is None

    def test_should_mask_contact_data_predicate(
        self, admin_user, campaign_manager_user, communication_team_user
    ):
        # Communication team is masked
        assert should_mask_contact_data(communication_team_user) is True

        # Admin and Campaign Manager are NOT masked
        assert should_mask_contact_data(admin_user) is False
        assert should_mask_contact_data(campaign_manager_user) is False

        # Unauthenticated is masked by default
        assert should_mask_contact_data(None) is True

    def test_service_level_contact_data_masking(
        self, admin_user, campaign_manager_user, communication_team_user
    ):
        raw_data = {
            "id": 1,
            "full_name": "Test Recipient",
            "email": "recipient@example.org",
            "phone": "+919876543210",
        }

        # Comm team sees masked data
        comm_masked = mask_contact_data(raw_data, communication_team_user)
        assert comm_masked["email"] == "r***@example.org"
        assert comm_masked["phone"] == "+91 98******10"
        assert comm_masked["full_name"] == "Test Recipient"

        # Admin sees unmasked data
        admin_data = mask_contact_data(raw_data, admin_user)
        assert admin_data["email"] == "recipient@example.org"
        assert admin_data["phone"] == "+919876543210"

        # Campaign Manager sees unmasked data
        mgr_data = mask_contact_data(raw_data, campaign_manager_user)
        assert mgr_data["email"] == "recipient@example.org"
        assert mgr_data["phone"] == "+919876543210"

    def test_serializer_level_contact_data_masking(
        self, admin_user, campaign_manager_user, communication_team_user
    ):
        member_instance = {
            "id": 101,
            "full_name": "Deepak Kumar",
            "email": "deepak@example.org",
            "phone": "+919876543210",
            "preferred_language": "hi",
        }

        factory = APIRequestFactory()

        # 1. Communication team context
        comm_req = factory.get("/api/v1/audience/101")
        comm_req.user = communication_team_user
        comm_serializer = SampleAudienceSerializer(
            member_instance, context={"request": comm_req}
        )
        assert comm_serializer.data["email"] == "d***@example.org"
        assert comm_serializer.data["phone"] == "+91 98******10"
        assert comm_serializer.data["full_name"] == "Deepak Kumar"

        # 2. Campaign Manager context
        mgr_req = factory.get("/api/v1/audience/101")
        mgr_req.user = campaign_manager_user
        mgr_serializer = SampleAudienceSerializer(
            member_instance, context={"request": mgr_req}
        )
        assert mgr_serializer.data["email"] == "deepak@example.org"
        assert mgr_serializer.data["phone"] == "+919876543210"

        # 3. Admin context
        admin_req = factory.get("/api/v1/audience/101")
        admin_req.user = admin_user
        admin_serializer = SampleAudienceSerializer(
            member_instance, context={"request": admin_req}
        )
        assert admin_serializer.data["email"] == "deepak@example.org"
        assert admin_serializer.data["phone"] == "+919876543210"


# ---------------------------------------------------------------------------
# 7. DRF Permission Classes - Deny By Default & Edge Cases
# ---------------------------------------------------------------------------

class UndefinedPermissionView(APIView):
    """View with HasPermission class but without required_permission set."""
    permission_classes = [HasPermission]

    def get(self, request):
        return Response({"status": "ok"})


@pytest.mark.django_db
class TestPermissionClassesDenyByDefault:
    """
    Verifies that HasPermission denies by default when unconfigured
    or when user is not authenticated or not active.
    """

    factory = APIRequestFactory()

    def test_has_permission_denies_by_default_if_view_unconfigured(self, admin_user):
        view = UndefinedPermissionView.as_view()
        req = self.factory.get("/dummy")
        force_authenticate(req, user=admin_user)
        # Even admin is denied if view declared no permissions
        response = view(req)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_has_permission_denies_unauthenticated(self):
        view = DummyUsersManageView.as_view()
        req = self.factory.get("/dummy")
        response = view(req)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_role_based_classes(self, admin_user, campaign_manager_user, communication_team_user):
        factory = APIRequestFactory()

        # Admin class
        class AdminOnlyView(APIView):
            permission_classes = [IsAdminRole]

            def get(self, request):
                return Response({"ok": True})

        view_admin = AdminOnlyView.as_view()

        req_admin = factory.get("/")
        force_authenticate(req_admin, user=admin_user)
        assert view_admin(req_admin).status_code == status.HTTP_200_OK

        req_mgr = factory.get("/")
        force_authenticate(req_mgr, user=campaign_manager_user)
        assert view_admin(req_mgr).status_code == status.HTTP_403_FORBIDDEN

        req_comm = factory.get("/")
        force_authenticate(req_comm, user=communication_team_user)
        assert view_admin(req_comm).status_code == status.HTTP_403_FORBIDDEN
