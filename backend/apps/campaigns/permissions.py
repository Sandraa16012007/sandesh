"""
Campaign-specific permissions.

PRD Section 6.3:
- ``campaigns.create``: create campaigns; edit, submit, link templates to, and
  delete **own drafts**.
- ``campaigns.manage``: edit any draft, approve, reject, revert to draft,
  cancel, or delete a campaign when dispatch is idle.

Object-level rules enforce creator-versus-manager (PRD 6.3 / 10.10).
Backend is authoritative; frontend visibility is only a mirror.
"""
from rest_framework.permissions import BasePermission

from apps.accounts.permissions import PermissionCode, user_has_permission

from .models import CampaignStatus


class CanManageCampaign(BasePermission):
    """
    Object-level permission for draft edit/delete/submit.

    Granted when:
    - the user has ``campaigns.manage`` (any campaign), or
    - the user has ``campaigns.create`` and is the campaign's creator
      (own draft).
    """

    message = "You do not have permission to perform this action on this campaign."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        return user_has_permission(user, PermissionCode.CAMPAIGNS_CREATE) or user_has_permission(
            user, PermissionCode.CAMPAIGNS_MANAGE
        )

    def has_object_permission(self, request, view, obj) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        if user_has_permission(user, PermissionCode.CAMPAIGNS_MANAGE):
            return True
        if (
            user_has_permission(user, PermissionCode.CAMPAIGNS_CREATE)
            and getattr(obj, "status", None) in {CampaignStatus.DRAFT, CampaignStatus.PENDING_APPROVAL}
        ):
            return True
        return False


class CanSubmitCampaign(BasePermission):
    """
    Object-level permission for submit-for-approval.

    Granted when the user is the campaign's creator or has ``campaigns.manage``.
    """

    message = "You do not have permission to submit this campaign for approval."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        return user_has_permission(user, PermissionCode.CAMPAIGNS_CREATE) or user_has_permission(
            user, PermissionCode.CAMPAIGNS_MANAGE
        )

    def has_object_permission(self, request, view, obj) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        if user_has_permission(user, PermissionCode.CAMPAIGNS_MANAGE):
            return True
        return getattr(obj, "created_by_id", None) == user.pk


class CanDeleteCampaign(CanManageCampaign):
    def has_object_permission(self, request, view, obj):
        return user_has_permission(request.user, PermissionCode.CAMPAIGNS_MANAGE) or (
            obj.status == CampaignStatus.DRAFT
            and getattr(obj, "created_by_id", None) == request.user.pk
            and user_has_permission(request.user, PermissionCode.CAMPAIGNS_CREATE)
        )


class CanApproveCampaign(BasePermission):
    """Requires ``campaigns.manage`` (approve/reject/revert/cancel)."""

    message = "You do not have permission to manage this campaign."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        return user_has_permission(user, PermissionCode.CAMPAIGNS_MANAGE)
