// Auth types — matches Django backend PRD Section 10.3 contract exactly

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: "ADMIN" | "CAMPAIGN_MANAGER" | "COMMUNICATION_TEAM" | null;
  status: "PENDING" | "INVITED" | "ACTIVE" | "DEACTIVATED";
  permissions: string[];
}

export interface UserProfile extends UserSummary {
  phone?: string | null;
  designation?: string;
  department?: { id: number; name: string } | null;
}

export interface LoginResponse {
  access: string;
  user: UserSummary;
}

export interface RegisterResponse {
  message: string;
}

export interface RefreshResponse {
  access: string;
}

export interface ForgotPasswordResponse {
  message: string;
}

export interface SetPasswordResponse {
  message: string;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: Record<string, string[]>;
}

export interface ApiErrorResponse {
  error: ApiErrorDetail;
}

export type AuthErrorCode =
  | "invalid_credentials"
  | "account_pending"
  | "account_deactivated"
  | "account_locked"
  | "token_not_valid"
  | "not_authenticated"
  | "validation_error"
  | "throttled";
