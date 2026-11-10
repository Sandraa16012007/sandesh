import { z } from "zod";

export const loginSchema = z.object({
  email: z
    .string()
    .min(1, "Email address is required.")
    .email("Enter a valid email address.")
    .transform((val) => val.toLowerCase().trim()),
  password: z.string().min(1, "Password is required."),
});

export type LoginFormData = z.infer<typeof loginSchema>;

export const registerSchema = z
  .object({
    full_name: z
      .string()
      .min(2, "Full name must be at least 2 characters.")
      .max(150, "Full name cannot exceed 150 characters."),
    email: z
      .string()
      .min(1, "Email address is required.")
      .email("Enter a valid email address.")
      .max(254, "Email address cannot exceed 254 characters.")
      .transform((val) => val.toLowerCase().trim()),
    phone: z
      .string()
      .max(16, "Phone number cannot exceed 16 digits.")
      .optional()
      .or(z.literal("")),
    password: z
      .string()
      .min(10, "Password must be at least 10 characters long.")
      .refine((val) => !/^\d+$/.test(val), {
        message: "Password cannot be entirely numeric.",
      }),
    password_confirm: z.string().min(1, "Please confirm your password."),
  })
  .refine((data) => data.password === data.password_confirm, {
    message: "Passwords do not match.",
    path: ["password_confirm"],
  })
  .refine(
    (data) => {
      const emailUsername = data.email.split("@")[0].toLowerCase();
      return (
        emailUsername.length < 3 ||
        !data.password.toLowerCase().includes(emailUsername)
      );
    },
    {
      message: "Password cannot contain or be similar to your email address.",
      path: ["password"],
    }
  );

export type RegisterFormData = z.infer<typeof registerSchema>;

export const forgotPasswordSchema = z.object({
  email: z
    .string()
    .min(1, "Email address is required.")
    .email("Enter a valid email address.")
    .transform((val) => val.toLowerCase().trim()),
});

export type ForgotPasswordFormData = z.infer<typeof forgotPasswordSchema>;

export const setPasswordSchema = z
  .object({
    password: z
      .string()
      .min(10, "Password must be at least 10 characters long.")
      .refine((val) => !/^\d+$/.test(val), {
        message: "Password cannot be entirely numeric.",
      }),
    password_confirm: z.string().min(1, "Please confirm your password."),
  })
  .refine((data) => data.password === data.password_confirm, {
    message: "Passwords do not match.",
    path: ["password_confirm"],
  });

export type SetPasswordFormData = z.infer<typeof setPasswordSchema>;

export const changePasswordSchema = z.object({
  current_password: z.string().min(1, "Current password is required."),
  new_password: z
    .string()
    .min(10, "New password must be at least 10 characters long.")
    .refine((val) => !/^\d+$/.test(val), {
      message: "New password cannot be entirely numeric.",
    }),
  new_password_confirm: z.string().min(1, "Please confirm your new password."),
})
.refine((data) => data.new_password === data.new_password_confirm, {
  message: "Passwords do not match.",
  path: ["new_password_confirm"],
});

export type ChangePasswordFormData = z.infer<typeof changePasswordSchema>;

