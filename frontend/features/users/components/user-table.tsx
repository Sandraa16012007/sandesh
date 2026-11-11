"use client";

import React from "react";
import Link from "next/link";
import type { UserListItem } from "@/types/users";
import { SearchIcon, UsersIcon } from "@/components/icons";
import type { ParsedApiError } from "@/lib/api-error";
import { formatDate, getInitials } from "../utils";
import { RoleBadge, UserStatusBadge } from "./user-badges";
import { UserRowActions } from "./user-row-actions";
import {
  EmptyState,
  ErrorState,
  TableSkeletonRows,
} from "./table-states";

export interface UserTableProps {
  users: UserListItem[];
  isLoading: boolean;
  isRefreshing: boolean;
  error: ParsedApiError | null;
  currentUserId?: number;
  hasFilters: boolean;
  onRetry: () => void;
  onClearFilters: () => void;
  onInvite: () => void;
  onViewDetails: (user: UserListItem) => void;
  onApprove: (user: UserListItem) => void;
  onReject: (user: UserListItem) => void;
  onChangeRole: (user: UserListItem) => void;
  onDeactivate: (user: UserListItem) => void;
  onReactivate: (user: UserListItem) => void;
  onResendInvite: (user: UserListItem) => void;
  onResetPassword: (user: UserListItem) => void;
}

export function UserTable({
  users,
  isLoading,
  isRefreshing,
  error,
  currentUserId,
  hasFilters,
  onRetry,
  onClearFilters,
  onInvite,
  onViewDetails,
  onApprove,
  onReject,
  onChangeRole,
  onDeactivate,
  onReactivate,
  onResendInvite,
  onResetPassword,
}: UserTableProps) {
  const showSkeleton = isLoading && users.length === 0;
  const showEmpty = !isLoading && !error && users.length === 0;

  return (
    <div
      className={`relative overflow-x-auto transition-opacity ${
        isRefreshing ? "opacity-60" : ""
      }`}
      aria-busy={isLoading}
    >
      <table className="w-full min-w-[860px] border-collapse text-left">
        <thead>
          <tr className="border-b border-[#E3E1F1]/70 bg-[#FAF9FD]">
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:px-6">
              Name
            </th>
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Email
            </th>
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Role
            </th>
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Status
            </th>
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Date Created
            </th>
            <th className="px-4 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:px-6">
              Actions
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#E3E1F1]/50 text-xs">
          {showSkeleton && <TableSkeletonRows rows={5} columns={6} />}

          {!showSkeleton && error && users.length === 0 && (
            <tr>
              <td colSpan={6}>
                <ErrorState
                  title="Users could not be loaded"
                  message={error.message}
                  onRetry={onRetry}
                />
              </td>
            </tr>
          )}

          {!showSkeleton && showEmpty && (
            <tr>
              <td colSpan={6}>
                {hasFilters ? (
                  <EmptyState
                    icon={SearchIcon}
                    title="No users match your filters"
                    description="Try a different name, email, role or status combination."
                    action={
                      <button
                        type="button"
                        onClick={onClearFilters}
                        className="inline-flex items-center rounded-xl border border-[#6D4FD3] bg-white px-3.5 py-2 text-xs font-semibold text-[#6D4FD3] transition-colors hover:bg-[#F5F3FF] cursor-pointer"
                      >
                        Clear filters
                      </button>
                    }
                  />
                ) : (
                  <EmptyState
                    icon={UsersIcon}
                    title="No users yet"
                    description="Invite your first team member to give them access to the SANDESH workspace."
                    action={
                      <button
                        type="button"
                        onClick={onInvite}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-[#6D4FD3] px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#5B3FBD] cursor-pointer"
                      >
                        Invite user
                      </button>
                    }
                  />
                )}
              </td>
            </tr>
          )}

          {!showSkeleton &&
            !error &&
            users.map((user) => (
              <tr
                key={user.id}
                className="group transition-colors hover:bg-[#FAF9FD]/80"
              >
                <td className="px-4 py-3.5 sm:px-6">
                  <div className="flex items-center gap-3">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#E9E2FB] bg-[#F4F0FD] text-[11px] font-bold text-[#6D4FD3]">
                      {getInitials(user.full_name)}
                    </div>
                    <div className="min-w-0">
                      <Link
                        href={`/users/${user.id}`}
                        className="block truncate font-semibold text-[#0F1222] transition-colors group-hover:text-[#6D4FD3]"
                      >
                        {user.full_name}
                      </Link>
                      <p className="mt-0.5 truncate text-[11px] text-[#5B607A]">
                        {user.designation || "Designation not set"}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3.5 text-[#5B607A]">
                  <span className="block max-w-[220px] truncate">
                    {user.email}
                  </span>
                </td>
                <td className="whitespace-nowrap px-4 py-3.5">
                  <RoleBadge role={user.role} />
                </td>
                <td className="whitespace-nowrap px-4 py-3.5">
                  <UserStatusBadge status={user.status} />
                </td>
                <td className="whitespace-nowrap px-4 py-3.5 font-medium text-[#5B607A]">
                  {formatDate(user.created_at)}
                </td>
                <td className="px-4 py-3.5 sm:px-6">
                  <UserRowActions
                    user={user}
                    currentUserId={currentUserId}
                    onViewDetails={onViewDetails}
                    onApprove={onApprove}
                    onReject={onReject}
                    onChangeRole={onChangeRole}
                    onDeactivate={onDeactivate}
                    onReactivate={onReactivate}
                    onResendInvite={onResendInvite}
                    onResetPassword={onResetPassword}
                  />
                </td>
              </tr>
            ))}
        </tbody>
      </table>

      {error && users.length > 0 && (
        <div className="border-t border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800 sm:px-6">
          {error.message}
        </div>
      )}
    </div>
  );
}
