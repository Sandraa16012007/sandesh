"use client";

import React, { useCallback, useMemo, useState } from "react";
import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import { Button } from "@/components/ui/button";
import { PlusIcon } from "@/components/icons";
import { useDebouncedValue } from "@/hooks";
import { useAppSelector } from "@/lib/store";
import type {
  UserListItem,
  UserRole,
  UserStatus,
} from "@/types/users";
import { USER_TABS, getRoleLabel } from "../constants";
import { useUsers } from "../hooks/useUsers";
import { UserFilters } from "./user-filters";
import { UserTable } from "./user-table";
import { Pagination } from "./pagination";
import { InviteUserDialog } from "./invite-user-dialog";
import { ApproveUserDialog } from "./approve-user-dialog";
import { RejectUserDialog } from "./reject-user-dialog";
import { EditUserRoleDialog } from "./edit-user-role-dialog";
import { DeactivateUserDialog } from "./deactivate-user-dialog";
import { ReactivateUserDialog } from "./reactivate-user-dialog";
import { ResendInviteDialog } from "./resend-invite-dialog";
import { ResetPasswordDialog } from "./reset-password-dialog";
import { UserDetailsDialog } from "./user-details-dialog";
import { InlineAlert } from "./inline-alert";

export interface UserManagementViewProps {
  initialStatus?: UserStatus | "";
}

type Banner = { tone: "success" | "error"; title: string; message: string };

export function UserManagementView({
  initialStatus = "",
}: UserManagementViewProps) {
  const currentUser = useAppSelector((state) => state.auth.user);

  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebouncedValue(searchInput, 400);
  const [role, setRole] = useState<UserRole | "">("");
  const [status, setStatus] = useState<UserStatus | "">(initialStatus);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const [inviteOpen, setInviteOpen] = useState(false);
  const [viewTarget, setViewTarget] = useState<UserListItem | null>(null);
  const [approveTarget, setApproveTarget] = useState<UserListItem | null>(null);
  const [rejectTarget, setRejectTarget] = useState<UserListItem | null>(null);
  const [changeRoleTarget, setChangeRoleTarget] = useState<UserListItem | null>(
    null
  );
  const [deactivateTarget, setDeactivateTarget] = useState<UserListItem | null>(
    null
  );
  const [reactivateTarget, setReactivateTarget] = useState<UserListItem | null>(
    null
  );
  const [resendTarget, setResendTarget] = useState<UserListItem | null>(null);
  const [resetTarget, setResetTarget] = useState<UserListItem | null>(null);
  const [banner, setBanner] = useState<Banner | null>(null);

  const handleOutOfRange = useCallback(() => setPage(1), []);

  const { data, isLoading, isRefreshing, error, refresh } = useUsers({
    page,
    pageSize,
    search: debouncedSearch,
    role,
    status,
    onOutOfRange: handleOutOfRange,
  });

  const users = useMemo(() => data?.results ?? [], [data]);
  const count = data?.count ?? 0;

  const hasFilters = Boolean(searchInput.trim() || role || status);

  const handleStatusFilter = (value: UserStatus | "") => {
    setStatus(value);
    setPage(1);
  };

  const handleTabChange = (tabStatus: UserStatus | "") => {
    setStatus(tabStatus);
    setPage(1);
  };

  const handleClearFilters = () => {
    setSearchInput("");
    setRole("");
    setStatus("");
    setPage(1);
  };

  const dismissBanner = useCallback(() => setBanner(null), []);

  const handleOperationSuccess = (
    title: string,
    message: string,
    refreshList = true
  ) => {
    setBanner({ tone: "success", title, message });
    if (refreshList) refresh();
  };

  return (
    <AppShell title="User Management" breadcrumb="Administration / Users">
      <div className="space-y-6 pb-12">
        {/* Page header */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              User Management
            </h1>
            <p className="mt-1 text-sm text-[#5B607A]">
              Manage workspace access, review registration requests and control
              user roles.
            </p>
          </div>

          <Can permission="users.manage">
            <Button
              type="button"
              variant="primary"
              onClick={() => setInviteOpen(true)}
              className="shrink-0 self-start sm:self-auto"
            >
              <PlusIcon size={17} strokeWidth={2.4} />
              Invite user
            </Button>
          </Can>
        </div>

        {banner && (
          <div aria-live="polite">
            <InlineAlert
              tone={banner.tone}
              title={banner.title}
              onDismiss={dismissBanner}
            >
              {banner.message}
            </InlineAlert>
          </div>
        )}

        {/* Tabs + filters */}
        <div className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
          <div
            role="tablist"
            aria-label="Filter users by status"
            className="flex gap-1 overflow-x-auto border-b border-[#E3E1F1]/70 px-2 sm:px-4"
          >
            {USER_TABS.map((tab) => {
              const isActive = tab.status === status;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => handleTabChange(tab.status)}
                  className={`relative shrink-0 whitespace-nowrap px-3 py-3 text-xs font-semibold transition-colors sm:px-4 sm:text-sm cursor-pointer ${
                    isActive
                      ? "text-[#6D4FD3]"
                      : "text-[#5B607A] hover:text-[#0F1222]"
                  }`}
                >
                  {tab.label}
                  {isActive && (
                    <span className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-[#6D4FD3]" />
                  )}
                </button>
              );
            })}
          </div>

          <UserFilters
            search={searchInput}
            onSearchChange={(value) => {
              setSearchInput(value);
              setPage(1);
            }}
            role={role}
            onRoleChange={(value) => {
              setRole(value);
              setPage(1);
            }}
            status={status}
            onStatusChange={handleStatusFilter}
            onClear={handleClearFilters}
            isRefreshing={isRefreshing}
          />
        </div>

        {/* Content — every tab (including Pending approvals) uses the same
            table and three-dot action menu so actions never depend on the tab. */}
        <div className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
          <UserTable
            users={users}
            isLoading={isLoading}
            isRefreshing={isRefreshing}
            error={error}
            currentUserId={currentUser?.id}
            hasFilters={hasFilters}
            onRetry={refresh}
            onClearFilters={handleClearFilters}
            onInvite={() => setInviteOpen(true)}
            onViewDetails={setViewTarget}
            onApprove={setApproveTarget}
            onReject={setRejectTarget}
            onChangeRole={setChangeRoleTarget}
            onDeactivate={setDeactivateTarget}
            onReactivate={setReactivateTarget}
            onResendInvite={setResendTarget}
            onResetPassword={setResetTarget}
          />
          <Pagination
            page={page}
            pageSize={pageSize}
            count={count}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setPage(1);
            }}
            disabled={isLoading}
          />
        </div>
      </div>

      {/* Dialogs */}
      <InviteUserDialog
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        onInvited={() => refresh()}
      />

      {viewTarget && (
        <UserDetailsDialog
          user={viewTarget}
          onClose={() => setViewTarget(null)}
        />
      )}

      {approveTarget && (
        <ApproveUserDialog
          user={approveTarget}
          onClose={() => setApproveTarget(null)}
          onApproved={() => {
            const name = approveTarget.full_name;
            setApproveTarget(null);
            handleOperationSuccess(
              "Registration approved",
              `${name} can now sign in to the workspace with the assigned role.`
            );
          }}
        />
      )}

      {changeRoleTarget && (
        <EditUserRoleDialog
          user={changeRoleTarget}
          onClose={() => setChangeRoleTarget(null)}
          onRoleChanged={(user) => {
            setChangeRoleTarget(null);
            handleOperationSuccess(
              "Role updated",
              `${user.full_name} now has the ${getRoleLabel(user.role)} role.`
            );
          }}
        />
      )}

      {rejectTarget && (
        <RejectUserDialog
          user={rejectTarget}
          onClose={() => setRejectTarget(null)}
          onRejected={() => {
            const name = rejectTarget.full_name;
            setRejectTarget(null);
            handleOperationSuccess(
              "Registration rejected",
              `${name}'s request was declined and the account has been deactivated.`
            );
          }}
        />
      )}

      {deactivateTarget && (
        <DeactivateUserDialog
          user={deactivateTarget}
          onClose={() => setDeactivateTarget(null)}
          onDeactivated={() => {
            const name = deactivateTarget.full_name;
            setDeactivateTarget(null);
            handleOperationSuccess(
              "Account deactivated",
              `${name} has been signed out and can no longer access the workspace.`
            );
          }}
        />
      )}

      {reactivateTarget && (
        <ReactivateUserDialog
          user={reactivateTarget}
          onClose={() => setReactivateTarget(null)}
          onReactivated={() => {
            const name = reactivateTarget.full_name;
            setReactivateTarget(null);
            handleOperationSuccess(
              "Account reactivated",
              `${name} can access the workspace again with the assigned role.`
            );
          }}
        />
      )}

      {resendTarget && (
        <ResendInviteDialog
          user={resendTarget}
          onClose={() => setResendTarget(null)}
          onResent={() => {
            const email = resendTarget.email;
            setResendTarget(null);
            handleOperationSuccess(
              "Invitation resent",
              `A new invitation email was sent to ${email}.`,
              false
            );
          }}
        />
      )}

      {resetTarget && (
        <ResetPasswordDialog
          user={resetTarget}
          onClose={() => setResetTarget(null)}
          onSent={() => {
            const email = resetTarget.email;
            setResetTarget(null);
            handleOperationSuccess(
              "Reset email sent",
              `Password reset instructions were sent to ${email}.`,
              false
            );
          }}
        />
      )}
    </AppShell>
  );
}
