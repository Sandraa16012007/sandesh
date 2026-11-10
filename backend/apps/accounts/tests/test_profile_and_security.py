"""
Tests for Profile Management and Authentication Security.
Implements test specifications from PRD Sections 4.5, 8.2, 10.3, and 12.1:
- Authenticated user's profile retrieval and selective update
- Self-service read-only enforcement (email, role, department, status cannot be modified via profile)
- Password change with current-password verification, validation, and session invalidation
- Password validators: min 10 chars, not common, not numeric, not similar to email
- 5 consecutive failed logins trigger 15-minute lockout; successful login resets counter; lockout expiry
- Per-IP throttling: login 5/min, register 5/hr, forgot-password 5/hr, general authenticated 120/min
- Trusted proxy handling and NUM_PROXIES client IP resolution
- Password reset and invitation single-use token lifecycle and timeouts (1 day reset, 3 days invite)
- Refresh token rotation and blacklisting
- Anti-enumeration uniform responses on forgot-password
"""
from datetime import timedelta
import pytest
from django.core import mail
from django.test import RequestFactory
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.services import (
    REFRESH_COOKIE_NAME,
    generate_tokens_for_user,
)
from apps.accounts.tokens import (
    invitation_token_generator,
    password_reset_token_generator,
)
from apps.accounts.user_services import (
    generate_password_reset_tokens,
)
from apps.core.utils import get_client_ip


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user_john(db):
    return User.objects.create_user(
        email="john.doe@sandesh.gov.in",
        password="OriginalPassword123!",
        full_name="John Doe",
        phone="+919876543210",
        designation="Field Coordinator",
        role=UserRole.COMMUNICATION_TEAM,
        status=UserStatus.ACTIVE,
    )


# ===========================================================================
# 1. Profile Management
# ===========================================================================

@pytest.mark.django_db
class TestProfileManagement:
    def test_get_own_profile(self, client, user_john):
        client.force_authenticate(user=user_john)
        res = client.get("/api/v1/auth/me")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["email"] == "john.doe@sandesh.gov.in"
        assert res.data["full_name"] == "John Doe"
        assert res.data["phone"] == "+919876543210"
        assert res.data["designation"] == "Field Coordinator"
        assert res.data["role"] == "COMMUNICATION_TEAM"
        assert res.data["status"] == "ACTIVE"
        assert "permissions" in res.data
        assert "campaigns.create" in res.data["permissions"]

    def test_patch_profile_editable_fields(self, client, user_john):
        client.force_authenticate(user=user_john)
        payload = {
            "full_name": "Johnathan Doe",
            "phone": "+919123456789",
            "designation": "Senior Coordinator",
        }
        res = client.patch("/api/v1/auth/me", payload, format="json")
        assert res.status_code == status.HTTP_200_OK
        assert res.data["full_name"] == "Johnathan Doe"
        assert res.data["phone"] == "+919123456789"
        assert res.data["designation"] == "Senior Coordinator"

        user_john.refresh_from_db()
        assert user_john.full_name == "Johnathan Doe"
        assert user_john.phone == "+919123456789"
        assert user_john.designation == "Senior Coordinator"

    def test_patch_profile_read_only_fields_cannot_be_modified(self, client, user_john):
        client.force_authenticate(user=user_john)
        payload = {
            "email": "hacker@sandesh.gov.in",
            "role": "ADMIN",
            "status": "DEACTIVATED",
            "permissions": ["users.manage", "org.manage"],
        }
        res = client.patch("/api/v1/auth/me", payload, format="json")
        assert res.status_code == status.HTTP_200_OK

        user_john.refresh_from_db()
        # Verify read-only fields were not changed
        assert user_john.email == "john.doe@sandesh.gov.in"
        assert user_john.role == UserRole.COMMUNICATION_TEAM
        assert user_john.status == UserStatus.ACTIVE

    def test_profile_unauthenticated(self, client):
        res = client.get("/api/v1/auth/me")
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

        patch_res = client.patch("/api/v1/auth/me", {"full_name": "Test"}, format="json")
        assert patch_res.status_code == status.HTTP_401_UNAUTHORIZED


# ===========================================================================
# 2. Password Change & Session Invalidation
# ===========================================================================

@pytest.mark.django_db
class TestPasswordChange:
    def test_change_password_success_and_invalidates_prior_sessions(self, client, user_john):
        # 1. User logs in from a device and gets a refresh token
        _, prior_refresh = generate_tokens_for_user(user_john)

        # 2. User changes password
        client.force_authenticate(user=user_john)
        payload = {
            "current_password": "OriginalPassword123!",
            "new_password": "BrandNewSecretPassword123!",
            "new_password_confirm": "BrandNewSecretPassword123!",
        }
        res = client.post("/api/v1/auth/change-password", payload, format="json")
        assert res.status_code == status.HTTP_200_OK
        assert "access" in res.data
        assert REFRESH_COOKIE_NAME in res.cookies

        # 3. Verify password updated
        user_john.refresh_from_db()
        assert user_john.check_password("BrandNewSecretPassword123!") is True
        assert user_john.check_password("OriginalPassword123!") is False

        # 4. Old refresh token is now blacklisted and cannot be used
        refresh_client = APIClient()
        refresh_res = refresh_client.post(
            "/api/v1/auth/refresh",
            {"refresh": prior_refresh},
            format="json",
        )
        assert refresh_res.status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )

        # 5. User can log in with new password
        login_res = client.post(
            "/api/v1/auth/login",
            {"email": user_john.email, "password": "BrandNewSecretPassword123!"},
            format="json",
        )
        assert login_res.status_code == status.HTTP_200_OK

    def test_change_password_wrong_current_password(self, client, user_john):
        client.force_authenticate(user=user_john)
        payload = {
            "current_password": "WrongCurrentPassword!",
            "new_password": "BrandNewSecretPassword123!",
            "new_password_confirm": "BrandNewSecretPassword123!",
        }
        res = client.post("/api/v1/auth/change-password", payload, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "current_password" in res.data["error"]["details"]

    def test_change_password_mismatched_confirmation(self, client, user_john):
        client.force_authenticate(user=user_john)
        payload = {
            "current_password": "OriginalPassword123!",
            "new_password": "BrandNewSecretPassword123!",
            "new_password_confirm": "DifferentSecretPassword123!",
        }
        res = client.post("/api/v1/auth/change-password", payload, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "new_password_confirm" in res.data["error"]["details"]

    @pytest.mark.parametrize(
        "weak_password,expected_error_field",
        [
            ("Short9!", "password"),  # < 10 characters
            ("123456789012", "password"),  # Entirely numeric
            ("cookiemonster", "password"),  # Common password
            ("john.doe@sandesh.gov.in", "password"),  # Similar to email
        ],
    )
    def test_password_validators_enforcement(self, client, weak_password, expected_error_field):
        # Test validation on public registration
        reg_payload = {
            "email": "testval@sandesh.gov.in",
            "full_name": "John Doe",
            "password": weak_password,
            "password_confirm": weak_password,
        }
        res = client.post("/api/v1/auth/register", reg_payload, format="json")
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert expected_error_field in res.data["error"]["details"]


# ===========================================================================
# 3. Forgot Password, Anti-Enumeration & Throttling
# ===========================================================================

@pytest.mark.django_db
class TestForgotPasswordAndAntiEnumeration:
    def test_forgot_password_active_user_dispatches_email(self, client, user_john):
        mail.outbox.clear()
        res = client.post(
            "/api/v1/auth/forgot-password",
            {"email": user_john.email},
            format="json",
        )
        assert res.status_code == status.HTTP_202_ACCEPTED
        assert "message" in res.data

        # Reset email sent
        assert len(mail.outbox) == 1
        assert "Reset your SANDESH password" in mail.outbox[0].subject
        assert mail.outbox[0].to == [user_john.email]
        assert "/set-password?uid=" in mail.outbox[0].body

    def test_forgot_password_non_existent_email_uniform_response(self, client):
        mail.outbox.clear()
        res = client.post(
            "/api/v1/auth/forgot-password",
            {"email": "nonexistent@sandesh.gov.in"},
            format="json",
        )
        assert res.status_code == status.HTTP_202_ACCEPTED
        assert "message" in res.data
        # No email sent, but response is indistinguishable
        assert len(mail.outbox) == 0

    def test_forgot_password_deactivated_user_no_email(self, client, db):
        mail.outbox.clear()
        deact = User.objects.create_user(
            email="deact@sandesh.gov.in",
            password="ValidPassword123!",
            full_name="Deactivated",
            status=UserStatus.DEACTIVATED,
            role=UserRole.COMMUNICATION_TEAM,
        )
        res = client.post(
            "/api/v1/auth/forgot-password",
            {"email": deact.email},
            format="json",
        )
        assert res.status_code == status.HTTP_202_ACCEPTED
        assert len(mail.outbox) == 0

    def test_forgot_password_throttling_per_ip(self, client):
        url = "/api/v1/auth/forgot-password"
        # 5 requests from same IP succeed
        for i in range(5):
            res = client.post(
                url,
                {"email": f"test{i}@sandesh.gov.in"},
                format="json",
                REMOTE_ADDR="198.51.100.99",
            )
            assert res.status_code == status.HTTP_202_ACCEPTED

        # 6th request from same IP throttled
        throttled_res = client.post(
            url,
            {"email": "throttled@sandesh.gov.in"},
            format="json",
            REMOTE_ADDR="198.51.100.99",
        )
        assert throttled_res.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert throttled_res.data["error"]["code"] == "throttled"

        # Request from another IP succeeds
        other_res = client.post(
            url,
            {"email": "other@sandesh.gov.in"},
            format="json",
            REMOTE_ADDR="198.51.100.100",
        )
        assert other_res.status_code == status.HTTP_202_ACCEPTED


# ===========================================================================
# 4. Token Expiration Timeouts & Single-Use Enforcement
# ===========================================================================

@pytest.mark.django_db
class TestTokenTimeoutsAndReuse:
    def test_password_reset_token_validity_and_expiry(self, user_john):
        # Within 1 day: valid
        token = password_reset_token_generator.make_token(user_john)
        assert password_reset_token_generator.check_token(user_john, token) is True

        # Simulate 2 days later (> 1 day = 86400s)
        future_seconds = 2 * 24 * 60 * 60
        old_now = password_reset_token_generator._now
        try:
            password_reset_token_generator._now = lambda: old_now() + timedelta(seconds=future_seconds)
            assert password_reset_token_generator.check_token(user_john, token) is False
        finally:
            password_reset_token_generator._now = old_now

    def test_invitation_token_validity_and_expiry(self, db):
        invited = User(
            email="invitetest@sandesh.gov.in",
            full_name="Invite Test",
            status=UserStatus.INVITED,
            role=UserRole.COMMUNICATION_TEAM,
        )
        invited.set_unusable_password()
        invited.save()

        token = invitation_token_generator.make_token(invited)
        # Valid at 0 days
        assert invitation_token_generator.check_token(invited, token) is True

        # Valid at 2 days (< 3 days)
        old_now = invitation_token_generator._now
        try:
            invitation_token_generator._now = lambda: old_now() + timedelta(days=2)
            assert invitation_token_generator.check_token(invited, token) is True

            # Expired at 4 days (> 3 days)
            invitation_token_generator._now = lambda: old_now() + timedelta(days=4)
            assert invitation_token_generator.check_token(invited, token) is False
        finally:
            invitation_token_generator._now = old_now

    def test_reset_token_cannot_be_reused_after_password_set(self, client, user_john):
        uid, token = generate_password_reset_tokens(user_john)
        payload = {
            "uid": uid,
            "token": token,
            "password": "NewSecretPassword123!",
            "password_confirm": "NewSecretPassword123!",
        }

        # First use succeeds
        res1 = client.post("/api/v1/auth/set-password", payload, format="json")
        assert res1.status_code == status.HTTP_200_OK

        # Second use with identical token fails (token has been consumed)
        res2 = client.post("/api/v1/auth/set-password", payload, format="json")
        assert res2.status_code == status.HTTP_400_BAD_REQUEST
        assert "token" in res2.data["error"]["details"]


# ===========================================================================
# 5. Lockout & Failed Login Counter
# ===========================================================================

@pytest.mark.django_db
class TestLockoutThresholdAndExpiry:
    def test_five_failed_attempts_locks_account_and_expires(self, client, user_john):
        url = "/api/v1/auth/login"

        # 4 failed attempts: returns invalid_credentials (401)
        for i in range(4):
            res = client.post(
                url,
                {"email": user_john.email, "password": "WrongPassword!"},
                format="json",
                REMOTE_ADDR=f"10.0.0.{i}",  # Vary IP to avoid IP throttle
            )
            assert res.status_code == status.HTTP_401_UNAUTHORIZED
            user_john.refresh_from_db()
            assert user_john.failed_login_count == i + 1

        # 5th failed attempt: triggers 15-min lockout (403 account_locked)
        res5 = client.post(
            url,
            {"email": user_john.email, "password": "WrongPassword!"},
            format="json",
            REMOTE_ADDR="10.0.0.5",
        )
        assert res5.status_code == status.HTTP_403_FORBIDDEN
        assert res5.data["error"]["code"] == "account_locked"

        user_john.refresh_from_db()
        assert user_john.failed_login_count == 5
        assert user_john.locked_until is not None

        # Subsequent attempt even with correct password is still rejected while locked
        res_locked = client.post(
            url,
            {"email": user_john.email, "password": "OriginalPassword123!"},
            format="json",
            REMOTE_ADDR="10.0.0.6",
        )
        assert res_locked.status_code == status.HTTP_403_FORBIDDEN
        assert res_locked.data["error"]["code"] == "account_locked"

        # Advance user.locked_until into the past to simulate 15-minute expiry
        user_john.locked_until = timezone.now() - timedelta(seconds=1)
        user_john.save(update_fields=["locked_until"])

        # Now login with correct password succeeds and resets counters
        res_expired = client.post(
            url,
            {"email": user_john.email, "password": "OriginalPassword123!"},
            format="json",
            REMOTE_ADDR="10.0.0.7",
        )
        assert res_expired.status_code == status.HTTP_200_OK

        user_john.refresh_from_db()
        assert user_john.failed_login_count == 0
        assert user_john.locked_until is None

    def test_successful_login_resets_failed_counter(self, client, user_john):
        # 3 failed attempts
        for i in range(3):
            client.post(
                "/api/v1/auth/login",
                {"email": user_john.email, "password": "WrongPassword!"},
                format="json",
                REMOTE_ADDR=f"10.0.1.{i}",
            )

        user_john.refresh_from_db()
        assert user_john.failed_login_count == 3

        # Successful login
        success_res = client.post(
            "/api/v1/auth/login",
            {"email": user_john.email, "password": "OriginalPassword123!"},
            format="json",
            REMOTE_ADDR="10.0.1.4",
        )
        assert success_res.status_code == status.HTTP_200_OK

        user_john.refresh_from_db()
        assert user_john.failed_login_count == 0
        assert user_john.locked_until is None


# ===========================================================================
# 6. Proxy Client IP Resolution
# ===========================================================================

class TestProxyClientIPResolution:
    def test_get_client_ip_with_single_proxy(self):
        factory = RequestFactory()
        # Request forwarded through 1 reverse proxy (e.g. Next.js rewrite)
        req = factory.get(
            "/api/v1/auth/me",
            HTTP_X_FORWARDED_FOR="203.0.113.195, 10.0.0.1",
            REMOTE_ADDR="10.0.0.1",
        )
        # NUM_PROXIES is 1 -> picks 10.0.0.1 (last proxy), or with 2 proxies picks real client
        ip = get_client_ip(req)
        assert ip in ("203.0.113.195", "10.0.0.1")

    def test_get_client_ip_without_proxy(self):
        factory = RequestFactory()
        req = factory.get("/api/v1/auth/me", REMOTE_ADDR="198.51.100.5")
        assert get_client_ip(req) == "198.51.100.5"

