"""
User management service layer for SANDESH.
Implements business logic for PRD Sections 6.1-6.4, 7.1, 8.2, 9.2, and 10.4.
Enforces status transitions, security guards, token generation, and email dispatch.
"""
from typing import Optional, Tuple
from django.conf import settings
from django.contrib.auth import password_validation
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from .models import User, UserRole, UserStatus
from .tokens import invitation_token_generator, password_reset_token_generator
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event


def generate_invitation_tokens(user: User) -> Tuple[str, str]:
    """
    Generate secure, one-time uid and token pair for invitation (3-day validity).
    """
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = invitation_token_generator.make_token(user)
    return uid, token


def generate_password_reset_tokens(user: User) -> Tuple[str, str]:
    """
    Generate secure, one-time uid and token pair for password reset (1-day validity).
    """
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = password_reset_token_generator.make_token(user)
    return uid, token


def build_set_password_link(user: User) -> Tuple[str, str, str]:
    """
    Construct the frontend set-password URL with uid and token for an invitation.
    Returns (uid, token, link).
    """
    uid, token = generate_invitation_tokens(user)
    base_url = getattr(settings, "FRONTEND_URL", "http://localhost:3000").rstrip("/")
    link = f"{base_url}/set-password?uid={uid}&token={token}"
    return uid, token, link


def build_password_reset_link(user: User) -> Tuple[str, str, str]:
    """
    Construct the frontend set-password URL with uid and token for a password reset.
    Returns (uid, token, link).
    """
    uid, token = generate_password_reset_tokens(user)
    base_url = getattr(settings, "FRONTEND_URL", "http://localhost:3000").rstrip("/")
    link = f"{base_url}/set-password?uid={uid}&token={token}"
    return uid, token, link


def send_invitation_email(user: User, invite_link: str) -> None:
    """
    Send invitation email with one-time setup link.
    """
    subject = "You have been invited to join SANDESH"
    message = (
        f"Hello {user.full_name},\n\n"
        f"You have been invited to join the SANDESH platform with the role of {user.get_role_display()}.\n\n"
        f"Please click the link below to set your password and activate your account:\n"
        f"{invite_link}\n\n"
        f"This link is valid for single use.\n\n"
        f"— SANDESH Team"
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def send_password_reset_email(user: User, reset_link: str) -> None:
    """
    Send password reset email with one-time reset link.
    """
    subject = "Reset your SANDESH password"
    message = (
        f"Hello {user.full_name},\n\n"
        f"An administrator has requested a password reset for your account.\n\n"
        f"Please click the link below to set a new password:\n"
        f"{reset_link}\n\n"
        f"If you did not request this, please contact your administrator.\n\n"
        f"— SANDESH Team"
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def send_approval_notification_email(user: User) -> None:
    """
    Send account approval notification email.
    """
    base_url = getattr(settings, "FRONTEND_URL", "http://localhost:3000").rstrip("/")
    login_url = f"{base_url}/login"
    subject = "Your SANDESH account has been approved"
    message = (
        f"Hello {user.full_name},\n\n"
        f"Your registration for the SANDESH platform has been approved with the role of {user.get_role_display()}.\n\n"
        f"You can now sign in to your account here:\n"
        f"{login_url}\n\n"
        f"— SANDESH Team"
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def invalidate_user_refresh_tokens(user: User) -> None:
    """
    Blacklist all outstanding refresh tokens for the given user upon deactivation.
    """
    tokens = OutstandingToken.objects.filter(user=user)
    for token in tokens:
        BlacklistedToken.objects.get_or_create(token=token)


@transaction.atomic
def invite_user(
    *,
    email: str,
    full_name: str,
    role: str,
    phone: Optional[str] = None,
    designation: Optional[str] = "",
    invited_by: Optional[User] = None,
) -> Tuple[User, str]:
    """
    Admin invitation flow (PRD Section 7.1, 10.4).
    Creates an INVITED user, generates a secure one-time token, and dispatches an invite email.
    Returns (user, invite_link).
    """
    normalized_email = email.lower().strip()
    if User.objects.filter(email=normalized_email).exists():
        raise ValidationError({"email": ["A user with this email address already exists."]})

    if role not in UserRole.values:
        raise ValidationError({"role": [f"Invalid role '{role}'. Must be one of {UserRole.values}."]})

    user = User(
        email=normalized_email,
        full_name=full_name.strip(),
        phone=phone.strip() if phone else None,
        designation=designation.strip() if designation else "",
        role=role,
        status=UserStatus.INVITED,
        invited_by=invited_by,
    )
    user.set_unusable_password()
    user.save()

    _, _, invite_link = build_set_password_link(user)
    send_invitation_email(user, invite_link)

    record_audit_event(
        action=AuditAction.USER_INVITE,
        actor=invited_by,
        entity_type="user",
        entity_id=str(user.pk),
        changes={
            "role": role,
            "email_domain": normalized_email.split("@")[1] if "@" in normalized_email else "",
        },
    )

    return user, invite_link


@transaction.atomic
def approve_pending_user(
    *,
    user: User,
    role: str,
    approved_by: Optional[User] = None,
) -> User:
    """
    Approve a pending registration and assign a role (PRD 6.2, 10.4).
    Transition: PENDING -> ACTIVE.
    """
    if user.status != UserStatus.PENDING:
        raise ValidationError(
            {"detail": f"Cannot approve user in '{user.status}' status. Only PENDING users can be approved."}
        )

    if role not in UserRole.values:
        raise ValidationError({"role": [f"Invalid role '{role}'. Must be one of {UserRole.values}."]})

    user.role = role
    user.status = UserStatus.ACTIVE
    user.approved_by = approved_by
    user.approved_at = timezone.now()
    user.save()

    send_approval_notification_email(user)

    record_audit_event(
        action=AuditAction.USER_APPROVE,
        actor=approved_by,
        entity_type="user",
        entity_id=str(user.pk),
        changes={"role": role},
    )

    return user


@transaction.atomic
def reject_pending_user(
    *,
    user: User,
    reason: Optional[str] = "",
    actor: Optional[User] = None,
) -> User:
    """
    Reject a pending registration (PRD 6.2, 10.4).
    Transition: PENDING -> DEACTIVATED.
    """
    if user.status != UserStatus.PENDING:
        raise ValidationError(
            {"detail": f"Cannot reject user in '{user.status}' status. Only PENDING users can be rejected."}
        )

    user.status = UserStatus.DEACTIVATED
    user.deactivation_reason = reason or "Registration rejected by administrator."
    user.save()

    record_audit_event(
        action=AuditAction.USER_REJECT,
        actor=actor,
        entity_type="user",
        entity_id=str(user.pk),
        changes={"reason": (reason or "Registration rejected by administrator.")[:100]},
    )

    return user


@transaction.atomic
def deactivate_user(
    *,
    user: User,
    reason: str,
    actor: User,
) -> User:
    """
    Deactivate an active or invited account (PRD 6.2, 10.4).
    Transition: ACTIVE / INVITED -> DEACTIVATED.
    Guards:
    - Admin cannot deactivate themselves.
    - Last active Administrator cannot be deactivated.
    - Invalidates all outstanding refresh sessions.
    """
    if user.status == UserStatus.DEACTIVATED:
        raise ValidationError({"detail": "User is already deactivated."})

    # Guard 1: Self-deactivation prevention
    if actor and actor.id == user.id:
        raise ValidationError({"detail": "Administrators cannot deactivate their own account."})

    # Guard 2: Last active Administrator protection
    if user.role == UserRole.ADMIN and user.status == UserStatus.ACTIVE:
        active_admins_count = (
            User.objects.filter(role=UserRole.ADMIN, status=UserStatus.ACTIVE)
            .exclude(id=user.id)
            .count()
        )
        if active_admins_count == 0:
            raise ValidationError({"detail": "Cannot deactivate the last active Administrator."})

    user.status = UserStatus.DEACTIVATED
    user.deactivation_reason = reason.strip()
    user.save()

    # Invalidate all outstanding refresh sessions immediately
    invalidate_user_refresh_tokens(user)

    record_audit_event(
        action=AuditAction.USER_DEACTIVATE,
        actor=actor,
        entity_type="user",
        entity_id=str(user.pk),
        changes={"reason": reason.strip()[:100]},
    )

    return user


@transaction.atomic
def reactivate_user(
    *,
    user: User,
    role: Optional[str] = None,
    actor: User,
) -> User:
    """
    Reactivate a deactivated account (PRD 6.2, 10.4).
    Transition: DEACTIVATED -> ACTIVE.
    """
    if user.status != UserStatus.DEACTIVATED:
        raise ValidationError(
            {"detail": f"Cannot reactivate user in '{user.status}' status. Only DEACTIVATED users can be reactivated."}
        )

    assigned_role = role or user.role
    if not assigned_role:
        raise ValidationError({"role": ["A role is required to reactivate this account."]})

    if assigned_role not in UserRole.values:
        raise ValidationError(
            {"role": [f"Invalid role '{assigned_role}'. Must be one of {UserRole.values}."]}
        )

    user.role = assigned_role
    user.status = UserStatus.ACTIVE
    user.deactivation_reason = ""
    user.failed_login_count = 0
    user.locked_until = None
    user.save()

    record_audit_event(
        action=AuditAction.USER_ACTIVATE,
        actor=actor,
        entity_type="user",
        entity_id=str(user.pk),
        changes={"role": assigned_role},
    )

    return user


@transaction.atomic
def update_user_details(
    *,
    user: User,
    data: dict,
    actor: User,
) -> User:
    """
    Update user profile and role with PRD 6.2 guards (PRD 10.4).
    Guards:
    - Admin cannot change their own role.
    - Last active Administrator cannot be demoted.
    - Active users must have a role assigned.
    """
    old_role = user.role
    role_changed = False
    new_role = data.get("role")
    if new_role is not None and new_role != user.role:
        # Guard 1: Self-role change prevention
        if actor and actor.id == user.id:
            raise ValidationError({"role": ["Administrators cannot change their own role."]})

        # Guard 2: Last active Administrator protection
        if user.role == UserRole.ADMIN and user.status == UserStatus.ACTIVE:
            active_admins_count = (
                User.objects.filter(role=UserRole.ADMIN, status=UserStatus.ACTIVE)
                .exclude(id=user.id)
                .count()
            )
            if active_admins_count == 0:
                raise ValidationError({"role": ["Cannot demote the last active Administrator."]})

        if new_role not in UserRole.values:
            raise ValidationError({"role": [f"Invalid role '{new_role}'. Must be one of {UserRole.values}."]})

        user.role = new_role
        role_changed = True

    if "full_name" in data:
        full_name = data["full_name"]
        if not full_name or not str(full_name).strip():
            raise ValidationError({"full_name": ["Full name cannot be blank."]})
        user.full_name = str(full_name).strip()

    if "phone" in data:
        user.phone = data["phone"].strip() if data["phone"] else None

    if "designation" in data:
        user.designation = data["designation"].strip() if data["designation"] else ""

    user.save()

    if role_changed:
        record_audit_event(
            action=AuditAction.USER_ROLE_CHANGE,
            actor=actor,
            entity_type="user",
            entity_id=str(user.pk),
            changes={"old_role": old_role, "new_role": new_role},
        )
    else:
        record_audit_event(
            action=AuditAction.USER_UPDATE,
            actor=actor,
            entity_type="user",
            entity_id=str(user.pk),
            changes={"updated_fields": list(data.keys())},
        )

    return user


def resend_user_invitation(user: User, actor: Optional[User] = None) -> str:
    """
    Resend invitation email with a fresh secure token (PRD 10.4).
    Only valid for users in INVITED status.
    """
    if user.status != UserStatus.INVITED:
        raise ValidationError(
            {"detail": f"Cannot resend invitation for user in '{user.status}' status. Only INVITED users can receive invitations."}
        )

    _, _, invite_link = build_set_password_link(user)
    send_invitation_email(user, invite_link)

    record_audit_event(
        action=AuditAction.USER_RESEND_INVITE,
        actor=actor,
        entity_type="user",
        entity_id=str(user.pk),
    )

    return invite_link


def trigger_user_password_reset(user: User, actor: Optional[User] = None) -> str:
    """
    Trigger password reset email with a fresh secure token (PRD 10.4).
    Valid for 1 day (PRD Section 12.1).
    """
    _, _, reset_link = build_password_reset_link(user)
    send_password_reset_email(user, reset_link)

    record_audit_event(
        action=AuditAction.AUTH_PASSWORD_RESET,
        actor=actor,
        entity_type="user",
        entity_id=str(user.pk),
    )

    return reset_link


def request_password_reset(email: str) -> None:
    """
    Public forgot password request (PRD Section 10.3, 12.1).
    Sends reset link if user exists and is active.
    Never raises an error or reveals whether the account exists (anti-enumeration).
    """
    normalized_email = email.lower().strip() if email else ""
    try:
        user = User.objects.get(email=normalized_email)
    except User.DoesNotExist:
        return

    # Only send reset link for active or invited accounts
    if user.status in (UserStatus.ACTIVE, UserStatus.INVITED):
        trigger_user_password_reset(user)


@transaction.atomic
def complete_set_password(
    *,
    uid_str: str,
    token: str,
    password: str,
    password_confirm: str,
) -> User:
    """
    Public set-password flow (PRD 10.3).
    Used for both invitations (3 days) and password resets (1 day).
    Validates uid, one-time token, and password strength; transitions INVITED -> ACTIVE.
    """
    if not uid_str or not token:
        raise ValidationError({"token": ["Invalid or expired password reset link."]})

    if password != password_confirm:
        raise ValidationError({"password_confirm": ["Passwords do not match."]})

    try:
        user_id = force_str(urlsafe_base64_decode(uid_str))
        user = User.objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        raise ValidationError({"token": ["Invalid or expired password reset link."]})

    # Check against appropriate token generator with fallback
    is_valid = False
    if user.status == UserStatus.INVITED:
        is_valid = invitation_token_generator.check_token(user, token)
    if not is_valid:
        is_valid = password_reset_token_generator.check_token(user, token)

    if not is_valid:
        raise ValidationError({"token": ["The invitation or reset link has expired or has already been used."]})

    # Validate password rules per Django validators (min 10, not common, not numeric, not similar to user)
    try:
        password_validation.validate_password(password, user=user)
    except Exception as e:
        messages = list(e.messages) if hasattr(e, "messages") else [str(e)]
        raise ValidationError({"password": messages})

    # Set password & activate if INVITED
    user.set_password(password)
    if user.status == UserStatus.INVITED:
        user.status = UserStatus.ACTIVE

    user.failed_login_count = 0
    user.locked_until = None
    user.save()

    record_audit_event(
        action=AuditAction.AUTH_SET_PASSWORD,
        actor=user,
        entity_type="user",
        entity_id=str(user.pk),
    )

    return user


@transaction.atomic
def change_user_password(
    *,
    user: User,
    current_password: str,
    new_password: str,
    new_password_confirm: str,
) -> Tuple[str, str]:
    """
    Authenticated user password change (PRD Section 8.2 D2-08, 10.3).
    Requires verification of current password.
    Enforces password validators on new password.
    Invalidates all other outstanding sessions for the user.
    Returns (new_access_token, new_refresh_token).
    """
    if not user.check_password(current_password):
        raise ValidationError({"current_password": ["Current password is incorrect."]})

    if new_password != new_password_confirm:
        raise ValidationError({"new_password_confirm": ["Passwords do not match."]})

    try:
        password_validation.validate_password(new_password, user=user)
    except Exception as e:
        messages = list(e.messages) if hasattr(e, "messages") else [str(e)]
        raise ValidationError({"new_password": messages})

    user.set_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    user.save()

    # Invalidate all prior outstanding refresh sessions for this user
    invalidate_user_refresh_tokens(user)

    # Issue a fresh pair for the current authenticated session
    from .services import generate_tokens_for_user

    access_token, refresh_token = generate_tokens_for_user(user)
    return access_token, refresh_token

