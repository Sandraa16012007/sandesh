"use client";

import React from "react";
import { Badge } from "@/components/ui/badge";
import type { UserRole, UserStatus } from "@/types/users";
import {
  USER_ROLE_BADGE_VARIANTS,
  USER_STATUS_BADGE_VARIANTS,
  getRoleLabel,
  getStatusLabel,
} from "../constants";

export function RoleBadge({ role }: { role: UserRole | null }) {
  if (!role) {
    return (
      <span className="text-xs text-[#9EA2B8] italic">Not assigned</span>
    );
  }
  return (
    <Badge
      variant={USER_ROLE_BADGE_VARIANTS[role] ?? "neutral"}
      showDot={false}
      size="sm"
    >
      {getRoleLabel(role)}
    </Badge>
  );
}

export function UserStatusBadge({ status }: { status: UserStatus }) {
  return (
    <Badge variant={USER_STATUS_BADGE_VARIANTS[status] ?? "neutral"} size="sm">
      {getStatusLabel(status)}
    </Badge>
  );
}
