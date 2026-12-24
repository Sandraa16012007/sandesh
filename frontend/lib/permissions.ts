/**
 * Centralized permissions constants, role mappings, and verification helpers.
 * Matches PRD Section 6.3, 6.4, 6.5, and 11.4 specifications.
 */

export const PermissionCodes = {
  DASHBOARD_VIEW: "dashboard.view",
  USERS_MANAGE: "users.manage",
  ORG_MANAGE: "org.manage",
  AUDIT_VIEW: "audit.view",
  AUDIENCE_VIEW: "audience.view",
  AUDIENCE_WRITE: "audience.write",
  AUDIENCE_DELETE: "audience.delete",
  AUDIENCE_IMPORT: "audience.import",
  SEGMENTS_VIEW: "segments.view",
  SEGMENTS_WRITE: "segments.write",
  CAMPAIGNS_VIEW: "campaigns.view",
  CAMPAIGNS_CREATE: "campaigns.create",
  CAMPAIGNS_MANAGE: "campaigns.manage",
  TEMPLATES_VIEW: "templates.view",
  TEMPLATES_WRITE: "templates.write",
  TEMPLATES_MANAGE: "templates.manage",
} as const;

export type PermissionCode =
  (typeof PermissionCodes)[keyof typeof PermissionCodes];

/**
 * Exact role-to-permission matrix from PRD Section 6.4.
 */
export const ROLE_PERMISSIONS: Record<string, PermissionCode[]> = {
  ADMIN: [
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
  CAMPAIGN_MANAGER: [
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
  COMMUNICATION_TEAM: [
    "dashboard.view",
    "audience.view",
    "segments.view",
    "campaigns.view",
    "campaigns.create",
    "templates.view",
    "templates.write",
  ],
};

/**
 * Route to required permission code mapping (PRD Section 6.5 & 11.4).
 */
export const ROUTE_PERMISSIONS: Record<string, PermissionCode> = {
  "/dashboard": "dashboard.view",
  "/audience": "audience.view",
  "/segments": "segments.view",
  "/campaigns": "campaigns.view",
  "/analytics": "campaigns.view",
  "/integrations": "campaigns.view",
  "/ai-studio": "campaigns.view",
  "/templates": "templates.view",
  "/users": "users.manage",
  "/settings": "org.manage",
  "/audit-logs": "audit.view",
};

/**
 * Check if a user possesses a specific permission or list of permissions.
 */
export function hasPermission(
  user: { permissions?: string[] } | null | undefined,
  permission: string | string[]
): boolean {
  if (!user || !user.permissions || !Array.isArray(user.permissions)) {
    return false;
  }
  if (Array.isArray(permission)) {
    return permission.every((p) => user.permissions?.includes(p));
  }
  return user.permissions.includes(permission);
}

/**
 * Check if a user possesses at least one of the specified permissions.
 */
export function hasAnyPermission(
  user: { permissions?: string[] } | null | undefined,
  permissions: string[]
): boolean {
  if (!user || !user.permissions || !Array.isArray(user.permissions)) {
    return false;
  }
  return permissions.some((p) => user.permissions?.includes(p));
}

/**
 * Check if a user has a specific role or belongs to one of the specified roles.
 */
export function hasRole(
  user: { role?: string | null } | null | undefined,
  role: string | string[]
): boolean {
  if (!user || !user.role) {
    return false;
  }
  if (Array.isArray(role)) {
    return role.includes(user.role);
  }
  return user.role === role;
}

/**
 * Communication Team has read-only access to audience and segments (PRD Section 6.4 & 6.5).
 */
export function isCommunicationTeam(
  user: { role?: string | null } | null | undefined
): boolean {
  return user?.role === "COMMUNICATION_TEAM";
}

/**
 * Check if user is an Administrator.
 */
export function isAdmin(
  user: { role?: string | null } | null | undefined
): boolean {
  return user?.role === "ADMIN";
}

/**
 * Resolves the required permission code for a given route path.
 */
export function getRequiredPermissionForPath(
  pathname: string
): PermissionCode | null {
  const normalized = pathname.toLowerCase().replace(/\/$/, "");
  for (const [route, perm] of Object.entries(ROUTE_PERMISSIONS)) {
    if (normalized === route || normalized.startsWith(`${route}/`)) {
      return perm;
    }
  }
  return null;
}

