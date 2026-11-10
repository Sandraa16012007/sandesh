import type { BadgeVariant } from "@/components/ui/badge";
import type { UserRole, UserStatus } from "@/types/users";

export const USER_ROLE_VALUES: UserRole[] = [
  "ADMIN",
  "CAMPAIGN_MANAGER",
  "COMMUNICATION_TEAM",
];

export const USER_ROLE_LABELS: Record<UserRole, string> = {
  ADMIN: "Administrator",
  CAMPAIGN_MANAGER: "Campaign Manager",
  COMMUNICATION_TEAM: "Communication Team",
};

export const USER_ROLE_OPTIONS = USER_ROLE_VALUES.map((value) => ({
  value,
  label: USER_ROLE_LABELS[value],
}));

export const USER_ROLE_BADGE_VARIANTS: Record<UserRole, BadgeVariant> = {
  ADMIN: "purple",
  CAMPAIGN_MANAGER: "info",
  COMMUNICATION_TEAM: "teal",
};

export const USER_STATUS_VALUES: UserStatus[] = [
  "PENDING",
  "INVITED",
  "ACTIVE",
  "DEACTIVATED",
];

export const USER_STATUS_LABELS: Record<UserStatus, string> = {
  PENDING: "Pending Approval",
  INVITED: "Invited",
  ACTIVE: "Active",
  DEACTIVATED: "Deactivated",
};

export const USER_STATUS_OPTIONS = USER_STATUS_VALUES.map((value) => ({
  value,
  label: USER_STATUS_LABELS[value],
}));

export const USER_STATUS_BADGE_VARIANTS: Record<UserStatus, BadgeVariant> = {
  PENDING: "warning",
  INVITED: "info",
  ACTIVE: "success",
  DEACTIVATED: "danger",
};

export interface UserTab {
  key: string;
  label: string;
  status: UserStatus | "";
}

export const USER_TABS: UserTab[] = [
  { key: "all", label: "All Users", status: "" },
  { key: "pending", label: "Pending Approval", status: "PENDING" },
  { key: "invited", label: "Invited", status: "INVITED" },
  { key: "active", label: "Active", status: "ACTIVE" },
  { key: "deactivated", label: "Deactivated", status: "DEACTIVATED" },
];

export const USER_PAGE_SIZE_OPTIONS = [10, 20, 50];

export function getRoleLabel(role: UserRole | null | undefined): string {
  if (!role) return "Not assigned";
  return USER_ROLE_LABELS[role] ?? role;
}

export function getStatusLabel(status: UserStatus | null | undefined): string {
  if (!status) return "Unknown";
  return USER_STATUS_LABELS[status] ?? status;
}
