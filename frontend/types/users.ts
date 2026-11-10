// User management types — matches the Hour 5A backend contract (PRD Section 10.4)

export type UserRole = "ADMIN" | "CAMPAIGN_MANAGER" | "COMMUNICATION_TEAM";

export type UserStatus = "PENDING" | "INVITED" | "ACTIVE" | "DEACTIVATED";

export interface DepartmentRef {
  id: number;
  name: string;
}

export interface UserRef {
  id: number;
  full_name: string;
  email: string;
}

export interface UserListItem {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  designation: string;
  role: UserRole | null;
  department: DepartmentRef | null;
  status: UserStatus;
  created_at: string;
}

export interface UserDetail extends UserListItem {
  deactivation_reason: string;
  invited_by: UserRef | null;
  approved_by: UserRef | null;
  approved_at: string | null;
  updated_at: string;
  last_login: string | null;
  permissions: string[];
}

export interface PaginatedUsers {
  count: number;
  next: string | null;
  previous: string | null;
  results: UserListItem[];
}

export interface UserListParams {
  page?: number;
  page_size?: number;
  search?: string;
  role?: UserRole | "";
  status?: UserStatus | "";
  ordering?: string;
}

export interface InviteUserPayload {
  email: string;
  full_name: string;
  role: UserRole;
  phone?: string;
  designation?: string;
}

export interface UpdateUserPayload {
  full_name?: string;
  phone?: string | null;
  designation?: string;
  role?: UserRole;
}

/** Debug-only responses may also include `invite_link` / `reset_link`. */
export interface InviteUserResponse extends UserDetail {
  invite_link?: string;
}

export interface UserActionMessageResponse {
  message: string;
  invite_link?: string;
  reset_link?: string;
}
