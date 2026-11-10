"use client";

import { useAppSelector } from "@/lib/store";
import {
  hasPermission,
  hasAnyPermission,
  hasRole,
  isCommunicationTeam,
  PermissionCode,
} from "@/lib/permissions";
import { UserProfile } from "@/types/auth";

/**
 * Reusable React hook checking if the current authenticated user has a permission (or all permissions).
 */
export function usePermission(permission: PermissionCode | string | string[]): boolean {
  const user = useAppSelector((state) => state.auth.user);
  return hasPermission(user, permission);
}

/**
 * Reusable React hook checking if the current authenticated user has any of the given permissions.
 */
export function useAnyPermission(permissions: string[]): boolean {
  const user = useAppSelector((state) => state.auth.user);
  return hasAnyPermission(user, permissions);
}

/**
 * Reusable React hook checking if the current authenticated user has a specific role.
 */
export function useHasRole(
  role: "ADMIN" | "CAMPAIGN_MANAGER" | "COMMUNICATION_TEAM" | string | string[]
): boolean {
  const user = useAppSelector((state) => state.auth.user);
  return hasRole(user, role);
}

/**
 * Hook checking if current user has read-only restrictions (Communication Team for audience/segments).
 */
export function useIsReadOnly(domain?: "audience" | "segments"): boolean {
  const user = useAppSelector((state) => state.auth.user);
  if (!user) return false;

  if (domain === "audience") {
    return isCommunicationTeam(user) || !hasPermission(user, "audience.write");
  }
  if (domain === "segments") {
    return isCommunicationTeam(user) || !hasPermission(user, "segments.write");
  }
  return isCommunicationTeam(user);
}

/**
 * Hook accessing the full user profile, effective permissions array, and session status.
 */
export function useCurrentUser(): {
  user: UserProfile | null;
  permissions: string[];
  isAuthenticated: boolean;
  isBootstrapped: boolean;
  isLoading: boolean;
} {
  const { user, isAuthenticated, isBootstrapped, isLoading, isLoadingProfile } =
    useAppSelector((state) => state.auth);

  return {
    user,
    permissions: user?.permissions || [],
    isAuthenticated,
    isBootstrapped,
    isLoading: isLoading || isLoadingProfile,
  };
}

