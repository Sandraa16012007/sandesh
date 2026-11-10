import { z } from "zod";
import { USER_ROLE_VALUES } from "./constants";
import type { UserRole } from "@/types/users";

export const inviteUserSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Enter the team member's full name.")
    .max(150, "Full name cannot exceed 150 characters."),
  email: z
    .string()
    .trim()
    .min(1, "Enter an email address.")
    .email("Enter a valid email address.")
    .max(254, "Email address cannot exceed 254 characters.")
    .transform((value) => value.toLowerCase()),
  role: z
    .string()
    .min(1, "Select a role for this team member.")
    .refine(
      (value) => USER_ROLE_VALUES.includes(value as UserRole),
      "Select a valid role."
    ),
});

export type InviteUserFormData = z.infer<typeof inviteUserSchema>;

export const editUserSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Full name must be at least 2 characters.")
    .max(150, "Full name cannot exceed 150 characters."),
  phone: z
    .string()
    .trim()
    .max(16, "Phone number cannot exceed 16 characters.")
    .optional()
    .or(z.literal("")),
  designation: z
    .string()
    .trim()
    .max(100, "Designation cannot exceed 100 characters.")
    .optional()
    .or(z.literal("")),
});

export type EditUserFormData = z.infer<typeof editUserSchema>;
