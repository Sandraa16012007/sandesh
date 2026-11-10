import { apiClient } from "./client";
import {
  InviteUserPayload,
  InviteUserResponse,
  PaginatedUsers,
  UpdateUserPayload,
  UserActionMessageResponse,
  UserDetail,
  UserListParams,
  UserRole,
} from "@/types/users";

/**
 * GET /api/v1/users
 * Server-side pagination, search (name/email), role & status filters.
 */
export async function listUsersApi(
  params: UserListParams = {}
): Promise<PaginatedUsers> {
  const response = await apiClient.get<PaginatedUsers>("/users", { params });
  return response.data;
}

/** GET /api/v1/users/{id} */
export async function getUserApi(id: number | string): Promise<UserDetail> {
  const response = await apiClient.get<UserDetail>(`/users/${id}`);
  return response.data;
}

/** POST /api/v1/users — invite a team member (creates an INVITED user). */
export async function inviteUserApi(
  payload: InviteUserPayload
): Promise<InviteUserResponse> {
  const response = await apiClient.post<InviteUserResponse>("/users", payload);
  return response.data;
}

/** PATCH /api/v1/users/{id} — profile / role update. */
export async function updateUserApi(
  id: number | string,
  payload: UpdateUserPayload
): Promise<UserDetail> {
  const response = await apiClient.patch<UserDetail>(
    `/users/${id}`,
    payload
  );
  return response.data;
}

/** POST /api/v1/users/{id}/approve — PENDING -> ACTIVE with required role. */
export async function approveUserApi(
  id: number | string,
  role: UserRole
): Promise<UserDetail> {
  const response = await apiClient.post<UserDetail>(`/users/${id}/approve`, {
    role,
  });
  return response.data;
}

/** POST /api/v1/users/{id}/reject — PENDING -> DEACTIVATED. */
export async function rejectUserApi(
  id: number | string,
  reason?: string
): Promise<UserDetail> {
  const response = await apiClient.post<UserDetail>(`/users/${id}/reject`, {
    reason: reason?.trim() || "",
  });
  return response.data;
}

/** POST /api/v1/users/{id}/deactivate — requires a reason. */
export async function deactivateUserApi(
  id: number | string,
  reason: string
): Promise<UserDetail> {
  const response = await apiClient.post<UserDetail>(
    `/users/${id}/deactivate`,
    { reason }
  );
  return response.data;
}

/** POST /api/v1/users/{id}/activate — DEACTIVATED -> ACTIVE. */
export async function activateUserApi(
  id: number | string,
  role?: UserRole
): Promise<UserDetail> {
  const response = await apiClient.post<UserDetail>(`/users/${id}/activate`, {
    ...(role ? { role } : {}),
  });
  return response.data;
}

/** POST /api/v1/users/{id}/resend-invite — INVITED users only. */
export async function resendInviteApi(
  id: number | string
): Promise<UserActionMessageResponse> {
  const response = await apiClient.post<UserActionMessageResponse>(
    `/users/${id}/resend-invite`
  );
  return response.data;
}

/** POST /api/v1/users/{id}/reset-password — sends admin-triggered reset email. */
export async function resetUserPasswordApi(
  id: number | string
): Promise<UserActionMessageResponse> {
  const response = await apiClient.post<UserActionMessageResponse>(
    `/users/${id}/reset-password`
  );
  return response.data;
}
