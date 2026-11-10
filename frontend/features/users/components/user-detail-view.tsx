"use client";

import React, { useCallback, useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import { Button } from "@/components/ui/button";
import { ChevronRightIcon, UsersIcon } from "@/components/icons";
import {
  getFieldError,
  parseApiError,
  type ParsedApiError,
} from "@/lib/api-error";
import { useAppSelector } from "@/lib/store";
import { updateUserApi } from "@/api/users";
import type { UserDetail, UserRole } from "@/types/users";
import {
  USER_ROLE_OPTIONS,
  getRoleLabel,
} from "../constants";
import { useUserDetail } from "../hooks/useUserDetail";
import { formatDate, formatDateTime, getInitials } from "../utils";
import { editUserSchema, type EditUserFormData } from "../schemas";
import { FormField, SelectField, inputClasses } from "./form-controls";
import { InlineAlert } from "./inline-alert";
import { RoleBadge, UserStatusBadge } from "./user-badges";
import { ErrorState } from "./table-states";
import { ConfirmActionDialog } from "./confirm-action-dialog";
import { DeactivateUserDialog } from "./deactivate-user-dialog";
import { ReactivateUserDialog } from "./reactivate-user-dialog";
import { ResendInviteDialog } from "./resend-invite-dialog";
import { ResetPasswordDialog } from "./reset-password-dialog";

interface Banner {
  tone: "success" | "error";
  title: string;
  message: string;
}

export interface UserDetailViewProps {
  userId: string;
}

export function UserDetailView({ userId }: UserDetailViewProps) {
  const currentUser = useAppSelector((state) => state.auth.user);
  const { user, isLoading, error, refresh } = useUserDetail(userId);
  const [banner, setBanner] = useState<Banner | null>(null);

  const [deactivateOpen, setDeactivateOpen] = useState(false);
  const [reactivateOpen, setReactivateOpen] = useState(false);
  const [resendOpen, setResendOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);

  const handleSaved = useCallback(
    (title: string, message: string) => {
      setBanner({ tone: "success", title, message });
      refresh();
    },
    [refresh]
  );

  const isSelf = Boolean(user && currentUser && user.id === currentUser.id);

  return (
    <AppShell title="User details" breadcrumb="Administration / Users / Details">
      <div className="space-y-6 pb-12">
        <Link
          href="/users"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#5B607A] transition-colors hover:text-[#6D4FD3]"
        >
          <ChevronRightIcon size={14} className="rotate-180" />
          Back to user management
        </Link>

        {isLoading && !user && <DetailSkeleton />}

        {!isLoading && error && !user && (
          <div className="rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
            <ErrorState
              title={
                error.status === 404 ? "User not found" : "User could not be loaded"
              }
              message={error.message}
              onRetry={refresh}
            />
          </div>
        )}

        {user && (
          <>
            {banner && (
              <div aria-live="polite">
                <InlineAlert
                  tone={banner.tone}
                  title={banner.title}
                  onDismiss={() => setBanner(null)}
                >
                  {banner.message}
                </InlineAlert>
              </div>
            )}

            {error && (
              <InlineAlert tone="error" title="Some details may be out of date">
                {error.message}
              </InlineAlert>
            )}

            {/* Identity header */}
            <div className="flex flex-col gap-4 rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between sm:p-6">
              <div className="flex min-w-0 items-center gap-4">
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border-2 border-[#E9E2FB] bg-[#F4F0FD] text-lg font-bold text-[#6D4FD3]">
                  {getInitials(user.full_name)}
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="truncate text-xl font-bold tracking-tight text-[#0F1222]">
                      {user.full_name}
                    </h1>
                    <UserStatusBadge status={user.status} />
                    {isSelf && (
                      <span className="rounded-full border border-[#E9E2FB] bg-[#F5F3FF] px-2 py-0.5 text-[10px] font-semibold text-[#6D4FD3]">
                        You
                      </span>
                    )}
                  </div>
                  <p className="mt-1 truncate text-sm text-[#5B607A]">
                    {user.email}
                  </p>
                </div>
              </div>

              <Can permission="users.manage">
                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  {user.status === "DEACTIVATED" && (
                    <Button
                      type="button"
                      variant="primary"
                      onClick={() => setReactivateOpen(true)}
                    >
                      Reactivate account
                    </Button>
                  )}
                  {(user.status === "ACTIVE" || user.status === "INVITED") &&
                    !isSelf && (
                      <Button
                        type="button"
                        variant="danger"
                        onClick={() => setDeactivateOpen(true)}
                      >
                        Deactivate
                      </Button>
                    )}
                  {user.status === "PENDING" && (
                    <Link
                      href="/users?status=PENDING"
                      className="inline-flex items-center justify-center rounded-xl border border-[#6D4FD3] bg-white px-4 py-2 text-sm font-semibold text-[#6D4FD3] transition-colors hover:bg-[#F5F3FF]"
                    >
                      Review in requests
                    </Link>
                  )}
                </div>
              </Can>
            </div>

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              {/* Left: profile + role */}
              <div className="space-y-6 lg:col-span-2">
                <ProfileCard
                  key={`profile-${user.id}-${user.updated_at}`}
                  user={user}
                  onSaved={handleSaved}
                />
                <RoleCard
                  key={`role-${user.id}-${user.updated_at}`}
                  user={user}
                  isSelf={isSelf}
                  onSaved={handleSaved}
                />
              </div>

              {/* Right: account metadata + security */}
              <div className="space-y-6">
                <AccountCard user={user} />

                <Can permission="users.manage">
                  <SecurityCard
                    user={user}
                    isSelf={isSelf}
                    onResend={() => setResendOpen(true)}
                    onReset={() => setResetOpen(true)}
                    onDeactivate={() => setDeactivateOpen(true)}
                    onReactivate={() => setReactivateOpen(true)}
                  />
                </Can>
              </div>
            </div>

            {deactivateOpen && (
              <DeactivateUserDialog
                user={user}
                onClose={() => setDeactivateOpen(false)}
                onDeactivated={() => {
                  setDeactivateOpen(false);
                  handleSaved(
                    "Account deactivated",
                    `${user.full_name} has been signed out and can no longer access the workspace.`
                  );
                }}
              />
            )}

            {reactivateOpen && (
              <ReactivateUserDialog
                user={user}
                onClose={() => setReactivateOpen(false)}
                onReactivated={() => {
                  setReactivateOpen(false);
                  handleSaved(
                    "Account reactivated",
                    `${user.full_name} can access the workspace again.`
                  );
                }}
              />
            )}

            {resendOpen && (
              <ResendInviteDialog
                user={user}
                onClose={() => setResendOpen(false)}
                onResent={() => {
                  setResendOpen(false);
                  setBanner({
                    tone: "success",
                    title: "Invitation resent",
                    message: `A new invitation email was sent to ${user.email}.`,
                  });
                }}
              />
            )}

            {resetOpen && (
              <ResetPasswordDialog
                user={user}
                onClose={() => setResetOpen(false)}
                onSent={() => {
                  setResetOpen(false);
                  setBanner({
                    tone: "success",
                    title: "Reset email sent",
                    message: `Password reset instructions were sent to ${user.email}.`,
                  });
                }}
              />
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}

function DetailSkeleton() {
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4 rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
        <div className="h-14 w-14 animate-pulse rounded-full bg-[#F0EEF8]" />
        <div className="space-y-2">
          <div className="h-4 w-40 animate-pulse rounded-md bg-[#F0EEF8]" />
          <div className="h-3 w-56 animate-pulse rounded-md bg-[#F0EEF8]" />
        </div>
      </div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="h-72 animate-pulse rounded-2xl border border-[#E3E1F1] bg-white lg:col-span-2" />
        <div className="h-72 animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
      </div>
    </div>
  );
}

function ProfileCard({
  user,
  onSaved,
}: {
  user: UserDetail;
  onSaved: (title: string, message: string) => void;
}) {
  const [serverError, setServerError] = useState<ParsedApiError | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<EditUserFormData>({
    resolver: zodResolver(editUserSchema),
    defaultValues: {
      full_name: user.full_name,
      phone: user.phone ?? "",
      designation: user.designation ?? "",
    },
  });

  const onSubmit = async (data: EditUserFormData) => {
    setServerError(null);
    try {
      await updateUserApi(user.id, {
        full_name: data.full_name,
        phone: data.phone?.trim() ? data.phone.trim() : null,
        designation: data.designation?.trim() ?? "",
      });
      onSaved("Profile updated", "The account details were saved successfully.");
    } catch (error: unknown) {
      const parsed = parseApiError(error);
      setServerError(parsed);
      (["full_name", "phone", "designation"] as const).forEach((field) => {
        const message = getFieldError(parsed, field);
        if (message) setError(field, { type: "server", message });
      });
    }
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="border-b border-[#E3E1F1]/70 p-5">
        <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
          Profile details
        </h2>
        <p className="mt-1 text-xs text-[#5B607A]">
          Update the team member&apos;s name and contact details.
        </p>
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 p-5" noValidate>
        {serverError && (
          <InlineAlert tone="error" title="Profile could not be updated">
            {serverError.message}
          </InlineAlert>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField
            label="Full name"
            htmlFor="detail-full-name"
            required
            error={errors.full_name?.message}
            className="sm:col-span-2"
          >
            <input
              id="detail-full-name"
              type="text"
              disabled={isSubmitting}
              className={inputClasses(Boolean(errors.full_name))}
              {...register("full_name")}
            />
          </FormField>

          <FormField
            label="Email address"
            htmlFor="detail-email"
            hint="Email is the sign-in identifier and cannot be changed here."
          >
            <input
              id="detail-email"
              type="email"
              value={user.email}
              readOnly
              className={`${inputClasses(false)} bg-[#FAF9FD] text-[#5B607A] cursor-not-allowed`}
            />
          </FormField>

          <FormField
            label="Department"
            htmlFor="detail-department"
            hint="Departments are managed in workspace settings."
          >
            <input
              id="detail-department"
              type="text"
              value={user.department?.name ?? "Not assigned"}
              readOnly
              className={`${inputClasses(false)} bg-[#FAF9FD] text-[#5B607A] cursor-not-allowed`}
            />
          </FormField>

          <FormField
            label="Phone"
            htmlFor="detail-phone"
            error={errors.phone?.message}
          >
            <input
              id="detail-phone"
              type="tel"
              placeholder="+91 98765 43210"
              disabled={isSubmitting}
              className={inputClasses(Boolean(errors.phone))}
              {...register("phone")}
            />
          </FormField>

          <FormField
            label="Designation"
            htmlFor="detail-designation"
            error={errors.designation?.message}
          >
            <input
              id="detail-designation"
              type="text"
              placeholder="e.g. Content Lead"
              disabled={isSubmitting}
              className={inputClasses(Boolean(errors.designation))}
              {...register("designation")}
            />
          </FormField>
        </div>

        <div className="flex justify-end pt-1">
          <Button
            type="submit"
            variant="primary"
            isLoading={isSubmitting}
            disabled={!isDirty}
          >
            Save changes
          </Button>
        </div>
      </form>
    </section>
  );
}

function RoleCard({
  user,
  isSelf,
  onSaved,
}: {
  user: UserDetail;
  isSelf: boolean;
  onSaved: (title: string, message: string) => void;
}) {
  const [role, setRole] = useState<UserRole | "">(user.role ?? "");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const disabled = isSelf || user.status === "PENDING";
  const canSubmit = !disabled && role !== "" && role !== user.role;

  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="border-b border-[#E3E1F1]/70 p-5">
        <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
          Role and access
        </h2>
        <p className="mt-1 text-xs text-[#5B607A]">
          Role changes take effect on the user&apos;s next request.
        </p>
      </div>

      <div className="space-y-4 p-5">
        {isSelf && (
          <InlineAlert tone="info">
            Administrators cannot change their own role.
          </InlineAlert>
        )}
        {user.status === "PENDING" && (
          <InlineAlert tone="info">
            Pending registrations are assigned a role during approval.
          </InlineAlert>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <FormField
            label="Assigned role"
            htmlFor="detail-role"
            error={validationError}
            className="flex-1"
          >
            <SelectField
              id="detail-role"
              value={role}
              placeholder="Select a role"
              options={USER_ROLE_OPTIONS}
              disabled={disabled}
              hasError={Boolean(validationError)}
              onChange={(event) => {
                setRole(event.target.value as UserRole | "");
                setValidationError(null);
              }}
            />
          </FormField>
          <Button
            type="button"
            variant="outline"
            disabled={!canSubmit}
            onClick={() => {
              if (!role) {
                setValidationError("Select a role.");
                return;
              }
              setConfirmOpen(true);
            }}
            className="sm:mb-0.5"
          >
            Update role
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3.5 py-2.5 text-xs text-[#5B607A]">
          <span>Current role:</span>
          <RoleBadge role={user.role} />
        </div>
      </div>

      {confirmOpen && role && (
        <ConfirmActionDialog
          title="Change this user's role?"
          description={`${user.full_name} will receive ${getRoleLabel(role)} permissions immediately.`}
          confirmLabel="Change role"
          onClose={() => setConfirmOpen(false)}
          onConfirm={async () => {
            await updateUserApi(user.id, { role });
          }}
          onSuccess={() => {
            setConfirmOpen(false);
            onSaved(
              "Role updated",
              `${user.full_name} now has the ${getRoleLabel(role)} role.`
            );
          }}
          errorTitle="Role could not be changed"
        >
          <p className="rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3.5 py-3 text-xs text-[#5B607A]">
            The user&apos;s navigation and available actions update right away.
          </p>
        </ConfirmActionDialog>
      )}
    </section>
  );
}

function AccountCard({ user }: { user: UserDetail }) {
  const rows: Array<{ label: string; value: React.ReactNode }> = [
    { label: "Status", value: <UserStatusBadge status={user.status} /> },
    { label: "Role", value: <RoleBadge role={user.role} /> },
    { label: "Date created", value: formatDate(user.created_at) },
    { label: "Last sign in", value: formatDateTime(user.last_login) },
    {
      label: "Invited by",
      value: user.invited_by ? (
        <span>
          {user.invited_by.full_name}
          <span className="block text-[11px] text-[#5B607A]">
            {user.invited_by.email}
          </span>
        </span>
      ) : (
        "—"
      ),
    },
    {
      label: "Approved by",
      value: user.approved_by ? (
        <span>
          {user.approved_by.full_name}
          <span className="block text-[11px] text-[#5B607A]">
            {formatDateTime(user.approved_at)}
          </span>
        </span>
      ) : (
        "—"
      ),
    },
  ];

  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="border-b border-[#E3E1F1]/70 p-5">
        <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
          Account details
        </h2>
        <p className="mt-1 text-xs text-[#5B607A]">
          Registration and approval history for this account.
        </p>
      </div>

      <dl className="divide-y divide-[#E3E1F1]/60">
        {rows.map((row) => (
          <div
            key={row.label}
            className="flex items-start justify-between gap-4 px-5 py-3"
          >
            <dt className="shrink-0 text-xs font-medium text-[#5B607A]">
              {row.label}
            </dt>
            <dd className="text-right text-xs font-medium text-[#0F1222]">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>

      {user.deactivation_reason && (
        <div className="border-t border-[#E3E1F1]/70 bg-rose-50/50 px-5 py-3">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-rose-700">
            Deactivation reason
          </p>
          <p className="mt-1 text-xs text-rose-900">
            {user.deactivation_reason}
          </p>
        </div>
      )}
    </section>
  );
}

function SecurityCard({
  user,
  isSelf,
  onResend,
  onReset,
  onDeactivate,
  onReactivate,
}: {
  user: UserDetail;
  isSelf: boolean;
  onResend: () => void;
  onReset: () => void;
  onDeactivate: () => void;
  onReactivate: () => void;
}) {
  const canDeactivate = (user.status === "ACTIVE" || user.status === "INVITED") && !isSelf;

  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="border-b border-[#E3E1F1]/70 p-5">
        <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
          Access and security
        </h2>
        <p className="mt-1 text-xs text-[#5B607A]">
          These actions email the user or change their access.
        </p>
      </div>

      <div className="space-y-2 p-4">
        {user.status === "INVITED" && (
          <SecurityAction
            title="Resend invitation"
            description="Send a fresh invitation link."
            onClick={onResend}
          />
        )}

        {user.status === "ACTIVE" && (
          <SecurityAction
            title="Reset password"
            description="Email a one-time password reset link."
            onClick={onReset}
          />
        )}

        {canDeactivate && (
          <SecurityAction
            title="Deactivate account"
            description="Block access and revoke active sessions."
            onClick={onDeactivate}
            danger
          />
        )}

        {user.status === "DEACTIVATED" && (
          <SecurityAction
            title="Reactivate account"
            description="Restore access with the assigned role."
            onClick={onReactivate}
          />
        )}

        {isSelf && (
          <InlineAlert tone="info">
            You cannot deactivate your own account.
          </InlineAlert>
        )}

        {!isSelf && user.status === "PENDING" && (
          <div className="flex items-start gap-2.5 rounded-xl border border-[#E9E2FB] bg-[#F5F3FF] p-3.5 text-xs text-[#5B607A]">
            <UsersIcon size={16} className="mt-0.5 shrink-0 text-[#6D4FD3]" />
            Review this registration from the Pending Approval tab to approve or
            reject it.
          </div>
        )}
      </div>
    </section>
  );
}

function SecurityAction({
  title,
  description,
  onClick,
  danger = false,
}: {
  title: string;
  description: string;
  onClick: () => void;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex w-full items-center justify-between gap-3 rounded-xl border border-[#E3E1F1] px-3.5 py-3 text-left transition-colors cursor-pointer ${
        danger
          ? "hover:border-rose-200 hover:bg-rose-50"
          : "hover:border-[#6D4FD3]/40 hover:bg-[#FAF9FD]"
      }`}
    >
      <span>
        <span
          className={`block text-xs font-semibold ${
            danger ? "text-rose-700" : "text-[#0F1222]"
          }`}
        >
          {title}
        </span>
        <span className="mt-0.5 block text-[11px] text-[#5B607A]">
          {description}
        </span>
      </span>
      <ChevronRightIcon
        size={15}
        className={danger ? "shrink-0 text-rose-500" : "shrink-0 text-[#9EA2B8]"}
      />
    </button>
  );
}
