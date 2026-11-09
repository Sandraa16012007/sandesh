"""
Comprehensive tests for authentication API endpoints and services.
Validates PRD Sections 4.5, 8.2, 10.3, and 12.1.
"""
from datetime import timedelta
import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.services import REFRESH_COOKIE_NAME, REFRESH_COOKIE_PATH


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def active_admin(db):
    return User.objects.create_superuser(
        email="admin@sandesh.gov.in",
        password="SuperAdminPassword123!",
        full_name="System Administrator",
    )


@pytest.fixture
def active_user(db):
    user = User.objects.create_user(
        email="campaign_mgr@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Campaign Manager User",
        status=UserStatus.ACTIVE,
        role=UserRole.CAMPAIGN_MANAGER,
    )
    return user


@pytest.fixture
def pending_user(db):
    return User.objects.create_user(
        email="pending@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Pending User",
        status=UserStatus.PENDING,
    )


@pytest.fixture
def invited_user(db):
    return User.objects.create_user(
        email="invited@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Invited User",
        status=UserStatus.INVITED,
    )


@pytest.fixture
def deactivated_user(db):
    return User.objects.create_user(
        email="deactivated@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Deactivated User",
        status=UserStatus.DEACTIVATED,
    )


@pytest.mark.django_db
class TestRegistration:
    def test_valid_registration_creates_pending_account_without_tokens(self, client):
        url = reverse("accounts:register")
        payload = {
            "email": "NEW_CITIZEN@SANDESH.GOV.IN",
            "full_name": "Citizen User",
            "phone": "+919876543210",
            "password": "StrongPassword2026!",
            "password_confirm": "StrongPassword2026!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        assert "message" in response.data
        assert "access" not in response.data
        assert REFRESH_COOKIE_NAME not in response.cookies

        # Verify user in database
        user = User.objects.get(email="new_citizen@sandesh.gov.in")
        assert user.full_name == "Citizen User"
        assert user.phone == "+919876543210"
        assert user.status == UserStatus.PENDING
        assert user.role is None
        assert user.is_active is False
        assert user.check_password("StrongPassword2026!")

    def test_duplicate_email_registration_rejected(self, client, active_user):
        url = reverse("accounts:register")
        payload = {
            "email": active_user.email.upper(),  # Test case-insensitivity
            "full_name": "Duplicate User",
            "password": "StrongPassword2026!",
            "password_confirm": "StrongPassword2026!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "validation_error"
        assert "email" in response.data["error"]["details"]

    def test_registration_password_mismatch_rejected(self, client):
        url = reverse("accounts:register")
        payload = {
            "email": "mismatch@sandesh.gov.in",
            "full_name": "Mismatch User",
            "password": "StrongPassword2026!",
            "password_confirm": "DifferentPassword2026!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"]["code"] == "validation_error"
        assert "password_confirm" in response.data["error"]["details"]

    def test_registration_password_validation_rules(self, client):
        url = reverse("accounts:register")

        # Too short (< 10 chars)
        res1 = client.post(
            url,
            {
                "email": "short@sandesh.gov.in",
                "full_name": "Short Pwd",
                "password": "Short1!",
                "password_confirm": "Short1!",
            },
            format="json",
        )
        assert res1.status_code == status.HTTP_400_BAD_REQUEST
        assert "password" in res1.data["error"]["details"]

        # Entirely numeric
        res2 = client.post(
            url,
            {
                "email": "numeric@sandesh.gov.in",
                "full_name": "Numeric Pwd",
                "password": "123456789012",
                "password_confirm": "123456789012",
            },
            format="json",
        )
        assert res2.status_code == status.HTTP_400_BAD_REQUEST
        assert "password" in res2.data["error"]["details"]

        # Similar to email
        res3 = client.post(
            url,
            {
                "email": "passwordking@sandesh.gov.in",
                "full_name": "Similar Pwd",
                "password": "passwordking",
                "password_confirm": "passwordking",
            },
            format="json",
        )
        assert res3.status_code == status.HTTP_400_BAD_REQUEST
        assert "password" in res3.data["error"]["details"]


@pytest.mark.django_db
class TestLogin:
    def test_successful_login(self, client, active_user):
        url = reverse("accounts:login")
        payload = {
            "email": active_user.email,
            "password": "ValidPassword123!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_200_OK

        # Access token in response body
        assert "access" in response.data
        assert isinstance(response.data["access"], str)

        # User payload
        user_data = response.data["user"]
        assert user_data["id"] == active_user.id
        assert user_data["email"] == active_user.email
        assert user_data["role"] == active_user.role
        assert user_data["status"] == UserStatus.ACTIVE
        assert "dashboard.view" in user_data["permissions"]

        # Refresh cookie
        assert REFRESH_COOKIE_NAME in response.cookies
        cookie = response.cookies[REFRESH_COOKIE_NAME]
        assert cookie["httponly"] is True
        assert cookie["samesite"] == "Lax"
        assert cookie["path"] == REFRESH_COOKIE_PATH

        # User state updated
        active_user.refresh_from_db()
        assert active_user.failed_login_count == 0
        assert active_user.locked_until is None
        assert active_user.last_login is not None

    def test_invalid_credentials_returns_401(self, client, active_user):
        url = reverse("accounts:login")
        payload = {
            "email": active_user.email,
            "password": "WrongPassword123!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["error"]["code"] == "invalid_credentials"

        active_user.refresh_from_db()
        assert active_user.failed_login_count == 1

    def test_nonexistent_email_returns_401(self, client):
        url = reverse("accounts:login")
        payload = {
            "email": "nonexistent@sandesh.gov.in",
            "password": "AnyPassword123!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["error"]["code"] == "invalid_credentials"

    def test_pending_account_cannot_login(self, client, pending_user):
        url = reverse("accounts:login")
        payload = {
            "email": pending_user.email,
            "password": "ValidPassword123!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["error"]["code"] == "account_pending"
        assert "access" not in response.data

    def test_invited_account_cannot_login(self, client, invited_user):
        url = reverse("accounts:login")
        payload = {
            "email": invited_user.email,
            "password": "ValidPassword123!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["error"]["code"] in ("account_pending", "account_invited")
        assert "access" not in response.data

    def test_deactivated_account_cannot_login(self, client, deactivated_user):
        url = reverse("accounts:login")
        payload = {
            "email": deactivated_user.email,
            "password": "ValidPassword123!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["error"]["code"] == "account_deactivated"
        assert "access" not in response.data

    def test_account_status_only_revealed_after_password_verified(self, client, pending_user):
        """
        PRD 10.3: If wrong password is entered for pending user, returns invalid_credentials (401).
        """
        url = reverse("accounts:login")
        payload = {
            "email": pending_user.email,
            "password": "WrongPassword123!",
        }

        response = client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["error"]["code"] == "invalid_credentials"

    def test_five_consecutive_failed_logins_trigger_15min_lockout(self, client, active_user):
        url = reverse("accounts:login")

        # 4 failed attempts from distinct IPs to avoid IP throttle interference
        for i in range(1, 5):
            res = client.post(
                url,
                {"email": active_user.email, "password": f"WrongPwd{i}!"},
                format="json",
                REMOTE_ADDR=f"10.0.0.{i}",
            )
            assert res.status_code == status.HTTP_401_UNAUTHORIZED
            assert res.data["error"]["code"] == "invalid_credentials"
            active_user.refresh_from_db()
            assert active_user.failed_login_count == i
            assert active_user.locked_until is None

        # 5th failed attempt triggers lockout
        res5 = client.post(
            url,
            {"email": active_user.email, "password": "WrongPwd5!"},
            format="json",
            REMOTE_ADDR="10.0.0.5",
        )
        assert res5.status_code == status.HTTP_403_FORBIDDEN
        assert res5.data["error"]["code"] == "account_locked"

        active_user.refresh_from_db()
        assert active_user.failed_login_count == 5
        assert active_user.locked_until is not None
        assert active_user.locked_until > timezone.now() + timedelta(minutes=14)

        # 6th attempt (even with CORRECT password) is rejected while locked
        res6 = client.post(
            url,
            {"email": active_user.email, "password": "ValidPassword123!"},
            format="json",
            REMOTE_ADDR="10.0.0.6",
        )
        assert res6.status_code == status.HTTP_403_FORBIDDEN
        assert res6.data["error"]["code"] == "account_locked"


@pytest.mark.django_db
class TestRefreshAndLogout:
    def test_refresh_rotates_token_and_blacklists_previous(self, client, active_user):
        # 1. Login to get initial refresh cookie
        login_res = client.post(
            reverse("accounts:login"),
            {"email": active_user.email, "password": "ValidPassword123!"},
            format="json",
        )
        assert login_res.status_code == status.HTTP_200_OK
        initial_refresh = login_res.cookies[REFRESH_COOKIE_NAME].value
        initial_access = login_res.data["access"]

        # 2. Call refresh endpoint with cookie
        client.cookies[REFRESH_COOKIE_NAME] = initial_refresh
        refresh_res = client.post(reverse("accounts:refresh"), format="json")

        assert refresh_res.status_code == status.HTTP_200_OK
        new_access = refresh_res.data["access"]
        assert new_access != initial_access

        new_refresh = refresh_res.cookies[REFRESH_COOKIE_NAME].value
        assert new_refresh != initial_refresh

        # 3. Old refresh token is blacklisted; reusing it must fail
        client.cookies[REFRESH_COOKIE_NAME] = initial_refresh
        stale_res = client.post(reverse("accounts:refresh"), format="json")
        assert stale_res.status_code == status.HTTP_401_UNAUTHORIZED
        assert stale_res.data["error"]["code"] == "token_not_valid"

        # 4. New refresh token works
        client.cookies[REFRESH_COOKIE_NAME] = new_refresh
        valid_res = client.post(reverse("accounts:refresh"), format="json")
        assert valid_res.status_code == status.HTTP_200_OK

    def test_logout_blacklists_refresh_token_and_clears_cookie(self, client, active_user):
        # 1. Login
        login_res = client.post(
            reverse("accounts:login"),
            {"email": active_user.email, "password": "ValidPassword123!"},
            format="json",
        )
        refresh_token = login_res.cookies[REFRESH_COOKIE_NAME].value

        # 2. Logout
        client.cookies[REFRESH_COOKIE_NAME] = refresh_token
        logout_res = client.post(reverse("accounts:logout"), format="json")
        assert logout_res.status_code == status.HTTP_204_NO_CONTENT

        # Cookie cleared
        cookie = logout_res.cookies[REFRESH_COOKIE_NAME]
        assert cookie.value == ""

        # 3. Refresh with the blacklisted token must fail
        client.cookies[REFRESH_COOKIE_NAME] = refresh_token
        refresh_res = client.post(reverse("accounts:refresh"), format="json")
        assert refresh_res.status_code == status.HTTP_401_UNAUTHORIZED
        assert refresh_res.data["error"]["code"] == "token_not_valid"

    def test_deactivated_user_cannot_refresh(self, client, active_user):
        # 1. Login
        login_res = client.post(
            reverse("accounts:login"),
            {"email": active_user.email, "password": "ValidPassword123!"},
            format="json",
        )
        refresh_token = login_res.cookies[REFRESH_COOKIE_NAME].value

        # 2. Deactivate user
        active_user.status = UserStatus.DEACTIVATED
        active_user.save()

        # 3. Attempt refresh
        client.cookies[REFRESH_COOKIE_NAME] = refresh_token
        refresh_res = client.post(reverse("accounts:refresh"), format="json")
        assert refresh_res.status_code == status.HTTP_403_FORBIDDEN
        assert refresh_res.data["error"]["code"] == "account_deactivated"


@pytest.mark.django_db
class TestThrottling:
    def test_login_throttling_per_ip(self, client, active_user):
        url = reverse("accounts:login")
        # 5 login attempts from the same IP are allowed by throttle
        for _ in range(5):
            res = client.post(
                url,
                {"email": active_user.email, "password": "WrongPassword!"},
                format="json",
                REMOTE_ADDR="198.51.100.1",
            )
            assert res.status_code in (
                status.HTTP_401_UNAUTHORIZED,
                status.HTTP_403_FORBIDDEN,
            )

        # 6th attempt from the same IP gets throttled
        throttled_res = client.post(
            url,
            {"email": active_user.email, "password": "WrongPassword!"},
            format="json",
            REMOTE_ADDR="198.51.100.1",
        )
        assert throttled_res.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert throttled_res.data["error"]["code"] == "throttled"

        # A request from a different IP is not blocked by that IP's throttle
        other_res = client.post(
            url,
            {"email": active_user.email, "password": "WrongPassword!"},
            format="json",
            REMOTE_ADDR="198.51.100.2",
        )
        assert other_res.status_code != status.HTTP_429_TOO_MANY_REQUESTS

    def test_registration_throttling_per_ip(self, client):
        url = reverse("accounts:register")
        # 5 registration requests from the same IP
        for i in range(5):
            res = client.post(
                url,
                {
                    "email": f"throttletest{i}@sandesh.gov.in",
                    "full_name": f"User {i}",
                    "password": "ValidPassword123!",
                    "password_confirm": "ValidPassword123!",
                },
                format="json",
                REMOTE_ADDR="198.51.100.10",
            )
            assert res.status_code == status.HTTP_201_CREATED

        # 6th registration attempt from the same IP gets throttled
        throttled_res = client.post(
            url,
            {
                "email": "throttletest6@sandesh.gov.in",
                "full_name": "User 6",
                "password": "ValidPassword123!",
                "password_confirm": "ValidPassword123!",
            },
            format="json",
            REMOTE_ADDR="198.51.100.10",
        )
        assert throttled_res.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert throttled_res.data["error"]["code"] == "throttled"

