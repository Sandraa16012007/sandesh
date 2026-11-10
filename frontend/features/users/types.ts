import type { UserRole, UserStatus } from "@/types/users";

/** Minimal shape shared by list rows and detail records for row actions. */
export interface UserActionTarget {
  id: number;
  full_name: string;
  email: string;
  role: UserRole | null;
  status: UserStatus;
}
