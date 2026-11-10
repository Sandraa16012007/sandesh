"use client";

import React from "react";
import { useAppSelector } from "@/lib/store";
import {
  hasPermission,
  hasAnyPermission,
  hasRole,
  PermissionCode,
} from "@/lib/permissions";

export interface CanProps {
  permission?: PermissionCode | string | string[];
  anyPermission?: Array<PermissionCode | string>;
  role?: "ADMIN" | "CAMPAIGN_MANAGER" | "COMMUNICATION_TEAM" | string | string[];
  not?: boolean;
  children: React.ReactNode;
  fallback?: React.ReactNode;
}

/**
 * Reusable permission and role authorization component.
 * Conditionally renders children if the authenticated user has the required permission/role.
 *
 * Example:
 *   <Can permission="campaigns.create">
 *     <button>Create Campaign</button>
 *   </Can>
 *
 *   <Can permission="users.manage" fallback={<p>Admin only</p>}>
 *     <UserAdminTable />
 *   </Can>
 */
export const Can: React.FC<CanProps> = ({
  permission,
  anyPermission,
  role,
  not = false,
  children,
  fallback = null,
}) => {
  const user = useAppSelector((state) => state.auth.user);

  let allowed = true;

  if (permission) {
    allowed = allowed && hasPermission(user, permission);
  }

  if (anyPermission && anyPermission.length > 0) {
    allowed = allowed && hasAnyPermission(user, anyPermission as string[]);
  }

  if (role) {
    allowed = allowed && hasRole(user, role);
  }

  const effectiveAllowed = not ? !allowed : allowed;

  if (!effectiveAllowed) {
    return <>{fallback}</>;
  }

  return <>{children}</>;
};

export default Can;

