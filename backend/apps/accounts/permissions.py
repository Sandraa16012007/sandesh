"""
Centralized permission codes and role-to-permission mapping for SANDESH.
Implements PRD Sections 6.3 and 6.4 specifications.
"""
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from .models import User, UserRole


class PermissionCode:
    """Central definition of all PRD permission codes (Section 6.3)."""

    # Dashboard
    DASHBOARD_VIEW = "dashboard.view"

    # Administration & Audit
    USERS_MANAGE = "users.manage"
    ORG_MANAGE = "org.manage"
    AUDIT_VIEW = "audit.view"

    # Audience
    AUDIENCE_VIEW = "audience.view"
    AUDIENCE_WRITE = "audience.write"
    AUDIENCE_DELETE = "audience.delete"
    AUDIENCE_IMPORT = "audience.import"

    # Segments
    SEGMENTS_VIEW = "segments.view"
    SEGMENTS_WRITE = "segments.write"

    # Campaigns
    CAMPAIGNS_VIEW = "campaigns.view"
    CAMPAIGNS_CREATE = "campaigns.create"
    CAMPAIGNS_MANAGE = "campaigns.manage"

    # Templates
    TEMPLATES_VIEW = "templates.view"
    TEMPLATES_WRITE = "templates.write"
    TEMPLATES_MANAGE = "templates.manage"


ALL_PERMISSIONS: set[str] = {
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
}

# Role -> Permission mapping matching PRD Section 6.4 exactly
ROLE_PERMISSIONS: dict[str, list[str]] = {
    UserRole.ADMIN: [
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
    ],
    UserRole.CAMPAIGN_MANAGER: [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.AUDIENCE_VIEW,
        PermissionCode.AUDIENCE_WRITE,
        PermissionCode.SEGMENTS_VIEW,
        PermissionCode.SEGMENTS_WRITE,
        PermissionCode.CAMPAIGNS_VIEW,
        PermissionCode.CAMPAIGNS_CREATE,
        PermissionCode.CAMPAIGNS_MANAGE,
        PermissionCode.TEMPLATES_VIEW,
        PermissionCode.TEMPLATES_WRITE,
        PermissionCode.TEMPLATES_MANAGE,
    ],
    UserRole.COMMUNICATION_TEAM: [
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.AUDIENCE_VIEW,
        PermissionCode.SEGMENTS_VIEW,
        PermissionCode.CAMPAIGNS_VIEW,
        PermissionCode.CAMPAIGNS_CREATE,
        PermissionCode.TEMPLATES_VIEW,
        PermissionCode.TEMPLATES_WRITE,
    ],
}


def get_user_permissions(user: User | None) -> list[str]:
    """
    Return effective permissions array for a user according to PRD Section 6.4.
    Evaluates against user's current status and role dynamically from the database.
    """
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return []

    # Superuser has all permissions
    if getattr(user, "is_superuser", False):
        return sorted(list(ALL_PERMISSIONS))

    if user.role:
        return ROLE_PERMISSIONS.get(user.role, []).copy()

    return []


def user_has_permission(user: User | None, permission_code: str) -> bool:
    """
    Check if the user currently possesses the given permission code.
    """
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return False
    return permission_code in get_user_permissions(user)


class HasPermission(BasePermission):
    """
    DRF permission class that checks permission code(s) against the authenticated user's current role.
    Denies by default if:
    - User is unauthenticated or inactive.
    - View does not specify `required_permission` or `required_permissions`.
    - User lacks any of the required permissions.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
            return False

        if getattr(user, "is_superuser", False):
            return True

        # Extract required permission(s) from view
        required_perm = getattr(view, "required_permission", None)
        required_perms = getattr(view, "required_permissions", None)

        perms_to_check: list[str] = []
        if required_perm:
            perms_to_check.append(required_perm)
        if required_perms:
            if isinstance(required_perms, (list, tuple, set)):
                perms_to_check.extend(required_perms)
            elif isinstance(required_perms, str):
                perms_to_check.append(required_perms)

        # Deny by default if the view did not specify any permissions
        if not perms_to_check:
            return False

        user_perms = set(get_user_permissions(user))
        return all(perm in user_perms for perm in perms_to_check)


def RequirePermission(permission_code: str) -> type[BasePermission]:
    """
    Factory creating a DRF BasePermission class requiring a specific permission code.
    Usage:
        permission_classes = [RequirePermission(PermissionCode.AUDIENCE_VIEW)]
    """

    class _SpecificPermission(BasePermission):
        message = f"Permission '{permission_code}' is required."

        def has_permission(self, request: Request, view: APIView) -> bool:
            user = getattr(request, "user", None)
            if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
                return False
            if getattr(user, "is_superuser", False):
                return True
            return user_has_permission(user, permission_code)

    _clean_name = permission_code.replace(".", "_")
    _SpecificPermission.__name__ = f"RequirePermission_{_clean_name}"
    _SpecificPermission.__qualname__ = f"RequirePermission_{_clean_name}"
    return _SpecificPermission


# Convenience permission classes for each PRD permission
HasDashboardView = RequirePermission(PermissionCode.DASHBOARD_VIEW)
HasUsersManage = RequirePermission(PermissionCode.USERS_MANAGE)
HasOrgManage = RequirePermission(PermissionCode.ORG_MANAGE)
HasAuditView = RequirePermission(PermissionCode.AUDIT_VIEW)

HasAudienceView = RequirePermission(PermissionCode.AUDIENCE_VIEW)
HasAudienceWrite = RequirePermission(PermissionCode.AUDIENCE_WRITE)
HasAudienceDelete = RequirePermission(PermissionCode.AUDIENCE_DELETE)
HasAudienceImport = RequirePermission(PermissionCode.AUDIENCE_IMPORT)

HasSegmentsView = RequirePermission(PermissionCode.SEGMENTS_VIEW)
HasSegmentsWrite = RequirePermission(PermissionCode.SEGMENTS_WRITE)

HasCampaignsView = RequirePermission(PermissionCode.CAMPAIGNS_VIEW)
HasCampaignsCreate = RequirePermission(PermissionCode.CAMPAIGNS_CREATE)
HasCampaignsManage = RequirePermission(PermissionCode.CAMPAIGNS_MANAGE)

HasTemplatesView = RequirePermission(PermissionCode.TEMPLATES_VIEW)
HasTemplatesWrite = RequirePermission(PermissionCode.TEMPLATES_WRITE)
HasTemplatesManage = RequirePermission(PermissionCode.TEMPLATES_MANAGE)


class IsAdminRole(BasePermission):
    """Requires user to have the ADMIN role."""

    message = "Administrator role is required."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
            return False
        return getattr(user, "is_superuser", False) or user.role == UserRole.ADMIN


class IsCampaignManagerRole(BasePermission):
    """Requires user to have the CAMPAIGN_MANAGER role."""

    message = "Campaign Manager role is required."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
            return False
        return getattr(user, "is_superuser", False) or user.role == UserRole.CAMPAIGN_MANAGER


class IsCommunicationTeamRole(BasePermission):
    """Requires user to have the COMMUNICATION_TEAM role."""

    message = "Communication Team role is required."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
            return False
        return getattr(user, "is_superuser", False) or user.role == UserRole.COMMUNICATION_TEAM
