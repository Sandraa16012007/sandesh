import { apiClient } from "./client";
import {
  LoginResponse,
  RegisterResponse,
  RefreshResponse,
  ForgotPasswordResponse,
  SetPasswordResponse,
} from "@/types/auth";

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  full_name: string;
  phone?: string;
  password: string;
  password_confirm: string;
}

export interface ForgotPasswordPayload {
  email: string;
}

export interface SetPasswordPayload {
  uid: string;
  token: string;
  password: string;
  password_confirm: string;
}

export async function loginApi(payload: LoginPayload): Promise<LoginResponse> {
  const response = await apiClient.post<LoginResponse>("/auth/login", payload);
  return response.data;
}

export async function registerApi(
  payload: RegisterPayload
): Promise<RegisterResponse> {
  const response = await apiClient.post<RegisterResponse>(
    "/auth/register",
    payload
  );
  return response.data;
}

export async function refreshApi(): Promise<RefreshResponse> {
  const response = await apiClient.post<RefreshResponse>("/auth/refresh", {});
  return response.data;
}

export async function logoutApi(): Promise<void> {
  await apiClient.post("/auth/logout", {});
}

export async function forgotPasswordApi(
  payload: ForgotPasswordPayload
): Promise<ForgotPasswordResponse> {
  const response = await apiClient.post<ForgotPasswordResponse>(
    "/auth/forgot-password",
    payload
  );
  return response.data;
}

export async function setPasswordApi(
  payload: SetPasswordPayload
): Promise<SetPasswordResponse> {
  const response = await apiClient.post<SetPasswordResponse>(
    "/auth/set-password",
    payload
  );
  return response.data;
}

