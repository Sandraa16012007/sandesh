"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ProfileIcon, ShieldAlertIcon } from "@/components/icons";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setUser, setAccessToken } from "@/features/auth/authSlice";
import {
  updateMeApi,
  changePasswordApi,
} from "@/api/auth";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import { FormField, inputClasses } from "@/features/users/components/form-controls";
import { InlineAlert } from "@/features/users/components/inline-alert";
import {
  changePasswordSchema,
  type ChangePasswordFormData,
} from "@/features/auth/schemas";

const ROLE_LABELS: Record<string, string> = {
  ADMIN: "Administrator",
  CAMPAIGN_MANAGER: "Campaign Manager",
  COMMUNICATION_TEAM: "Communication Team",
};

const profileSchema = z.object({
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

export type ProfileFormData = z.infer<typeof profileSchema>;

export default function ProfilePage() {
  const dispatch = useAppDispatch();
  const user = useAppSelector((state) => state.auth.user);

  const [isLoading, setIsLoading] = useState(!Boolean(user));
  const [profileError, setProfileError] = useState<ParsedApiError | null>(
    null
  );
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<ParsedApiError | null>(
    null
  );
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);

  // -----------------------------------------------------------
  // Profile edit form (full_name, phone, designation)
  // -----------------------------------------------------------
  const {
    register: registerProfile,
    handleSubmit: handleProfileSubmit,
    reset: resetProfile,
    formState: {
      errors: profileErrors,
      isSubmitting: isUpdatingProfile,
    },
  } = useForm<ProfileFormData>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      full_name: user?.full_name || "",
      phone: user?.phone || "",
      designation: user?.designation || "",
    },
  });

  // -----------------------------------------------------------
  // Password change form
  // -----------------------------------------------------------
  const {
    register: registerPassword,
    handleSubmit: handlePasswordSubmit,
    watch,
    reset: resetPassword,
    formState: {
      errors: passwordErrors,
      isSubmitting: isChangingPassword,
    },
  } = useForm<ChangePasswordFormData>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      new_password_confirm: "",
    },
  });

  const enteredNewPassword = watch("new_password") || "";
  const hasMinLength = enteredNewPassword.length >= 10;
  const isNotNumeric =
    !/^\d+$/.test(enteredNewPassword) && enteredNewPassword.length > 0;

  // Keep form defaults in sync when the Redux profile updates
  useEffect(() => {
    if (user) {
      resetProfile({
        full_name: user.full_name,
        phone: user.phone || "",
        designation: user.designation || "",
      });
      setIsLoading(false);
    }
  }, [user, resetProfile]);

  const handleProfileUpdate = useCallback(
    async (data: ProfileFormData) => {
      setProfileError(null);
      setProfileSuccess(null);
      try {
        const updatedUser = await updateMeApi({
          full_name: data.full_name,
          phone: data.phone?.trim() || undefined,
          designation: data.designation?.trim() || undefined,
        });
        dispatch(setUser(updatedUser));
        setProfileSuccess("Your profile has been updated successfully.");
        resetProfile({
          full_name: updatedUser.full_name,
          phone: updatedUser.phone || "",
          designation: updatedUser.designation || "",
        });
      } catch (err: unknown) {
        const parsed = parseApiError(err);
        setProfileError(parsed);
      }
    },
    [dispatch, resetProfile]
  );

  const handlePasswordChange = useCallback(
    async (data: ChangePasswordFormData) => {
      setPasswordError(null);
      setPasswordSuccess(null);
      try {
        const response = await changePasswordApi({
          current_password: data.current_password,
          new_password: data.new_password,
          new_password_confirm: data.new_password_confirm,
        });
        // Access token rotated by the server; keep Redux in sync.
        dispatch(setAccessToken(response.access));
        setPasswordSuccess(
          "Your password has been updated successfully. Please sign in again if required."
        );
        // Clear sensitive fields for security.
        resetPassword({
          current_password: "",
          new_password: "",
          new_password_confirm: "",
        });
      } catch (err: unknown) {
        const parsed = parseApiError(err);
        setPasswordError(parsed);
      }
    },
    [dispatch, resetPassword]
  );

  // Loading state while session is still being restored
  if (isLoading && !user) {
    return (
      <AuthGate>
        <AppShell title="Profile" breadcrumb="Account / Profile">
          <div className="max-w-2xl space-y-6 pb-12">
            <div className="flex flex-col items-center justify-center py-20">
              <div className="h-10 w-40 animate-pulse rounded-md bg-[#E9E6F4]" />
              <p className="mt-4 text-xs text-[#5B607A]">
                Restoring your session…
              </p>
            </div>
          </div>
        </AppShell>
      </AuthGate>
    );
  }

  return (
    <AuthGate>
      <AppShell title="Profile" breadcrumb="Account / Profile">
        <div className="max-w-2xl space-y-6 pb-12">
          {/* Page header */}
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              My Profile
            </h1>
            <p className="text-sm text-[#5B607A] mt-1">
              Manage your personal information and account security.
            </p>
          </div>

          {user && (
            <>
              {/* Profile update result banners */}
              {profileError && (
                <InlineAlert tone="error" title="Profile could not be updated">
                  {profileError.message}
                </InlineAlert>
              )}
              {profileSuccess && (
                <InlineAlert
                  tone="success"
                  title="Profile updated"
                  onDismiss={() => setProfileSuccess(null)}
                >
                  {profileSuccess}
                </InlineAlert>
              )}

              {/* -----------------------------------------------------------
                   Profile card — editable fields + read-only account details
                   ----------------------------------------------------------- */}
              <div
                className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs overflow-hidden"
              >
                <div className="px-6 pt-6 pb-5 border-b border-[#E3E1F1]/70">
                  <div className="flex items-center gap-3">
                    <ProfileIcon size={20} className="text-[#6D4FD3]" />
                    <h2 className="text-base font-semibold text-[#0F1222]">
                      Profile Information
                    </h2>
                  </div>
                  <p className="mt-1 text-xs text-[#5B607A]">
                    Update your personal details. Email, role, and department
                    are read-only.
                  </p>
                </div>

                <form
                  onSubmit={handleProfileSubmit(handleProfileUpdate)}
                  className="p-5 space-y-5"
                  noValidate
                >
                  <div className="space-y-4">
                    <FormField
                      label="Full Name"
                      htmlFor="profile-full-name"
                      required
                      error={profileErrors.full_name?.message}
                    >
                      <input
                        id="profile-full-name"
                        type="text"
                        autoComplete="name"
                        placeholder="e.g. Dr. Rajesh Sharma"
                        disabled={isUpdatingProfile}
                        className={inputClasses(
                          Boolean(profileErrors.full_name)
                        )}
                        {...registerProfile("full_name")}
                      />
                      {profileErrors.full_name && (
                        <p className="text-xs text-rose-600 font-medium">
                          {profileErrors.full_name.message}
                        </p>
                      )}
                    </FormField>

                    <FormField
                      label="Phone Number"
                      htmlFor="profile-phone"
                      error={profileErrors.phone?.message}
                    >
                      <input
                        id="profile-phone"
                        type="tel"
                        autoComplete="tel"
                        placeholder="+91 98765 43210"
                        disabled={isUpdatingProfile}
                        className={inputClasses(Boolean(profileErrors.phone))}
                        {...registerProfile("phone")}
                      />
                      {profileErrors.phone && (
                        <p className="text-xs text-rose-600 font-medium">
                          {profileErrors.phone.message}
                        </p>
                      )}
                    </FormField>

                    <FormField
                      label="Designation"
                      htmlFor="profile-designation"
                      error={profileErrors.designation?.message}
                    >
                      <input
                        id="profile-designation"
                        type="text"
                        autoComplete="organization"
                        placeholder="e.g. Field Coordinator"
                        disabled={isUpdatingProfile}
                        className={inputClasses(
                          Boolean(profileErrors.designation)
                        )}
                        {...registerProfile("designation")}
                      />
                      {profileErrors.designation && (
                        <p className="text-xs text-rose-600 font-medium">
                          {profileErrors.designation.message}
                        </p>
                      )}
                    </FormField>
                  </div>

                  <div className="flex justify-end pt-2">
                    <Button
                      type="submit"
                      variant="primary"
                      isLoading={isUpdatingProfile}
                      disabled={isUpdatingProfile}
                    >
                      Save changes
                    </Button>
                  </div>
                </form>

                {/* Read-only account details */}
                <div className="border-t border-[#E3E1F1]/70 bg-[#FAF9FD]/50 p-5">
                  <h3 className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A] mb-3">
                    Account details
                  </h3>
                  <div className="space-y-3">
                    <div className="flex items-start gap-4 px-5 py-2">
                      <span
                        className="text-xs font-medium text-[#5B607A] w-28 shrink-0"
                      >
                        Email Address
                      </span>
                      <span className="text-sm text-[#0F1222] flex-1 break-all">
                        {user.email}
                      </span>
                    </div>
                    <div className="flex items-start gap-4 px-5 py-2">
                      <span
                        className="text-xs font-medium text-[#5B607A] w-28 shrink-0"
                      >
                        Role
                      </span>
                      <span className="flex-1">
                        <Badge variant="purple" size="sm">
                          {ROLE_LABELS[user.role ?? ""] ?? user.role ?? "—"}
                        </Badge>
                      </span>
                    </div>
                    <div className="flex items-start gap-4 px-5 py-2">
                      <span
                        className="text-xs font-medium text-[#5B607A] w-28 shrink-0"
                      >
                        Department
                      </span>
                      <span className="text-sm text-[#0F1222] flex-1">
                        {user.department?.name || (
                          <span className="text-[#9EA2B8]">—</span>
                        )}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* -----------------------------------------------------------
                   Password change card
                   ----------------------------------------------------------- */}
              <div
                className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs overflow-hidden"
              >
                <div className="px-6 pt-6 pb-5 border-b border-[#E3E1F1]/70">
                  <div className="flex items-center gap-3">
                    <ShieldAlertIcon size={20} className="text-[#6D4FD3]" />
                    <h2 className="text-base font-semibold text-[#0F1222]">
                      Change password
                    </h2>
                  </div>
                  <p className="mt-1 text-xs text-[#5B607A]">
                    Use your current password to securely update your account
                    password.
                  </p>
                </div>

                <form
                  onSubmit={handlePasswordSubmit(handlePasswordChange)}
                  className="p-5 space-y-4"
                  noValidate
                >
                  {passwordError && (
                    <InlineAlert
                      tone="error"
                      title="Password could not be updated"
                    >
                      {passwordError.message}
                    </InlineAlert>
                  )}
                  {passwordSuccess && (
                    <InlineAlert
                      tone="success"
                      title="Password updated"
                      onDismiss={() => setPasswordSuccess(null)}
                    >
                      {passwordSuccess}
                    </InlineAlert>
                  )}

                  {/* Current Password */}
                  <FormField
                    label="Current Password"
                    htmlFor="password-current"
                    required
                    error={passwordErrors.current_password?.message}
                  >
                    <div className="relative">
                      <input
                        id="password-current"
                        type="password"
                        autoComplete="current-password"
                        placeholder="Enter your current password"
                        disabled={isChangingPassword}
                        className={inputClasses(
                          Boolean(passwordErrors.current_password)
                        )}
                        {...registerPassword("current_password")}
                      />
                    </div>
                    {passwordErrors.current_password && (
                      <p className="text-xs text-rose-600 font-medium">
                        {passwordErrors.current_password.message}
                      </p>
                    )}
                  </FormField>

                  {/* New Password */}
                  <FormField
                    label="New Password"
                    htmlFor="password-new"
                    required
                    error={passwordErrors.new_password?.message}
                  >
                    <div className="relative">
                      <input
                        id="password-new"
                        type="password"
                        autoComplete="new-password"
                        placeholder="Minimum 10 characters"
                        disabled={isChangingPassword}
                        className={inputClasses(
                          Boolean(passwordErrors.new_password)
                        )}
                        {...registerPassword("new_password")}
                      />
                    </div>

                    {/* Password requirements checklist */}
                    <div className="p-2.5 rounded-xl bg-[#FAF9FD] border border-[#E9E2FB] space-y-1 mt-1 text-[11px]">
                      <p className="font-semibold text-[#2B366D]">
                        Password requirements:
                      </p>
                      <div className="flex items-center gap-1.5">
                        <span
                          className={
                            hasMinLength
                              ? "text-emerald-600 font-bold"
                              : "text-[#5B607A]"
                          }
                        >
                          {hasMinLength ? "✓" : "•"}
                        </span>
                        <span className={
                          hasMinLength ? "text-emerald-700" : "text-[#5B607A]"
                        }>
                          At least 10 characters long
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <span
                          className={
                            isNotNumeric
                              ? "text-emerald-600 font-bold"
                              : "text-[#5B607A]"
                          }
                        >
                          {isNotNumeric ? "✓" : "•"}
                        </span>
                        <span className={
                          isNotNumeric ? "text-emerald-700" : "text-[#5B607A]"
                        }>
                          Cannot be entirely numeric
                        </span>
                      </div>
                    </div>

                    {passwordErrors.new_password && (
                      <p className="text-xs text-rose-600 font-medium">
                        {passwordErrors.new_password.message}
                      </p>
                    )}
                  </FormField>

                  {/* Confirm New Password */}
                  <FormField
                    label="Confirm New Password"
                    htmlFor="password-confirm"
                    required
                    error={passwordErrors.new_password_confirm?.message}
                  >
                    <input
                      id="password-confirm"
                      type="password"
                      autoComplete="new-password"
                      placeholder="Re-enter your new password"
                      disabled={isChangingPassword}
                      className={inputClasses(
                        Boolean(passwordErrors.new_password_confirm)
                      )}
                      {...registerPassword("new_password_confirm")}
                    />
                    {passwordErrors.new_password_confirm && (
                      <p className="text-xs text-rose-600 font-medium">
                        {passwordErrors.new_password_confirm.message}
                      </p>
                    )}
                  </FormField>

                  <div className="flex justify-end pt-2">
                    <Button
                      type="submit"
                      variant="primary"
                      isLoading={isChangingPassword}
                      disabled={isChangingPassword}
                    >
                      Update password
                    </Button>
                  </div>
                </form>
              </div>
            </>
          )}
        </div>
      </AppShell>
    </AuthGate>
  );
}
