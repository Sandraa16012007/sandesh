"""
Authentication and token management services for SANDESH.
Implements PRD Sections 4.5, 6.4, 8.2, 10.3, and 12.1.
"""
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .exceptions import (
    AccountDeactivated,
    AccountInvited,
    AccountLocked,
    AccountPending,
    InvalidCredentials,
    TokenNotValid,
)
from .models import User, UserRole, UserStatus

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth/"
REFRESH_COOKIE_AGE = 7 * 24 * 60 * 60  # 7 days in seconds

ROLE_PERMISSIONS: dict[str, list[str]] = {
    UserRole.ADMIN: [
        "dashboard.view",
        "users.manage",
        "org.manage",
        "audit.view",
        "audience.view",
        "audience.write",
        "audience.delete",
        "audience.import",
        "segments.view",
        "segments.write",
        "campaigns.view",
        "campaigns.create",
        "campaigns.manage",
        "templates.view",
        "templates.write",
        "templates.manage",
    ],
    UserRole.CAMPAIGN_MANAGER: [
        "dashboard.view",
        "audience.view",
        "audience.write",
        "segments.view",
        "segments.write",
        "campaigns.view",
        "campaigns.create",
        "campaigns.manage",
        "templates.view",
        "templates.write",
        "templates.manage",
    ],
    UserRole.COMMUNICATION_TEAM: [
        "dashboard.view",
        "audience.view",
        "segments.view",
        "campaigns.view",
        "campaigns.create",
        "templates.view",
        "templates.write",
    ],
}


def get_user_permissions(user: User) -> list[str]:
    """
    Return permissions array for user according to PRD Section 6.4.
    """
    if not user.is_active:
        return []
    if user.is_superuser:
        all_perms: set[str] = set()
        for perms in ROLE_PERMISSIONS.values():
            all_perms.update(perms)
        return sorted(list(all_perms))
    if user.role:
        return ROLE_PERMISSIONS.get(user.role, [])
    return []


def authenticate_user(email: str, password: str) -> User:
    """
    Authenticate user by email and password.
    Enforces account lockout (5 failed attempts -> 15 min lock).
    Enforces that status errors are only revealed after password is verified.
    """
    email = email.lower().strip() if email else ""
    try:
        user = User.objects.get(email=email)
    except User.DoesNotExist:
        # Mitigate timing attacks by running password hasher
        User().set_password(password)
        raise InvalidCredentials()

    now = timezone.now()

    # 1. Check if account is currently locked
    if user.locked_until:
        if user.locked_until > now:
            raise AccountLocked()
        else:
            # Lockout period expired; reset lockout state
            user.locked_until = None
            user.failed_login_count = 0
            user.save(update_fields=["locked_until", "failed_login_count"])

    # 2. Verify password
    if not user.check_password(password):
        user.failed_login_count += 1
        if user.failed_login_count >= 5:
            user.locked_until = now + timedelta(minutes=15)
            user.save(update_fields=["failed_login_count", "locked_until"])
            raise AccountLocked()
        user.save(update_fields=["failed_login_count"])
        raise InvalidCredentials()

    # 3. Password is correct. Check status per PRD 10.3:
    # Status errors are only revealed after the password is verified.
    if user.status == UserStatus.PENDING:
        raise AccountPending()
    elif user.status == UserStatus.INVITED:
        raise AccountInvited()
    elif user.status == UserStatus.DEACTIVATED:
        raise AccountDeactivated()

    if user.status != UserStatus.ACTIVE:
        raise AccountPending()

    # 4. Successful login: reset failed login count & lockout, update last_login
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login = now
    user.save(update_fields=["failed_login_count", "locked_until", "last_login"])

    return user


def generate_tokens_for_user(user: User) -> tuple[str, str]:
    """
    Generate a new access token (15 min) and refresh token (7 days) for the user.
    """
    refresh = RefreshToken.for_user(user)
    access = str(refresh.access_token)
    return access, str(refresh)


def set_refresh_cookie(response: Response, refresh_token_str: str) -> None:
    """
    Set httpOnly refresh token cookie scoped to /api/v1/auth/.
    """
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token_str,
        max_age=REFRESH_COOKIE_AGE,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        samesite="Lax",
        secure=not settings.DEBUG,
    )


def clear_refresh_cookie(response: Response) -> None:
    """
    Clear refresh token cookie.
    """
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        samesite="Lax",
    )


def rotate_refresh_token(refresh_token_str: str | None) -> tuple[str, str, User]:
    """
    Rotate refresh token, blacklisting the old token and returning (new_access, new_refresh, user).
    Rejects blacklisted tokens and non-active users.
    """
    if not refresh_token_str:
        raise TokenNotValid("Refresh token is required.")

    try:
        old_token = RefreshToken(refresh_token_str)
        user_id = old_token.payload.get("user_id")
        user = User.objects.get(id=user_id)
    except (TokenError, InvalidToken, User.DoesNotExist) as e:
        raise TokenNotValid("Token is invalid or expired.") from e

    if not user.is_active:
        if user.status == UserStatus.DEACTIVATED:
            raise AccountDeactivated()
        raise AccountPending()

    # Blacklist the old refresh token
    try:
        old_token.blacklist()
    except Exception as e:
        raise TokenNotValid("Token is invalid or expired.") from e

    # Generate new pair
    new_refresh = RefreshToken.for_user(user)
    new_access = str(new_refresh.access_token)

    return new_access, str(new_refresh), user


def blacklist_refresh_token(refresh_token_str: str | None) -> None:
    """
    Blacklist the given refresh token if present.
    """
    if not refresh_token_str:
        return
    try:
        token = RefreshToken(refresh_token_str)
        token.blacklist()
    except Exception:
        # Ignore already invalid or expired tokens on logout
        pass

