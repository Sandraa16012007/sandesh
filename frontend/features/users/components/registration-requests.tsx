"use client";

import React from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CheckIcon, CloseIcon, SearchIcon, UsersIcon } from "@/components/icons";
import type { ParsedApiError } from "@/lib/api-error";
import type { UserListItem } from "@/types/users";
import { formatDate, getInitials } from "../utils";
import { EmptyState, ErrorState, ListSkeletonRows } from "./table-states";
import { Pagination } from "./pagination";

export interface RegistrationRequestsProps {
  users: UserListItem[];
  count: number;
  isLoading: boolean;
  isRefreshing: boolean;
  error: ParsedApiError | null;
  page: number;
  pageSize: number;
  hasFilters: boolean;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
  onRetry: () => void;
  onClearFilters: () => void;
  onApprove: (user: UserListItem) => void;
  onReject: (user: UserListItem) => void;
}

export function RegistrationRequests({
  users,
  count,
  isLoading,
  isRefreshing,
  error,
  page,
  pageSize,
  hasFilters,
  onPageChange,
  onPageSizeChange,
  onRetry,
  onClearFilters,
  onApprove,
  onReject,
}: RegistrationRequestsProps) {
  const showSkeleton = isLoading && users.length === 0;
  const showEmpty = !isLoading && !error && users.length === 0;

  return (
    <div className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="border-b border-[#E3E1F1]/70 p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
            Registration requests
          </h2>
          {count > 0 && (
            <Badge variant="warning" size="sm" showDot={false}>
              {count} pending
            </Badge>
          )}
          {isRefreshing && (
            <span
              className="ml-auto inline-flex items-center gap-1.5 text-[11px] font-medium text-[#6D4FD3]"
              role="status"
            >
              <span className="h-3 w-3 animate-spin rounded-full border-2 border-[#6D4FD3]/30 border-t-[#6D4FD3]" />
              Updating…
            </span>
          )}
        </div>
        <p className="mt-1 text-xs text-[#5B607A]">
          Review users requesting access to your workspace.
        </p>
      </div>

      <div
        className={`transition-opacity ${isRefreshing ? "opacity-60" : ""}`}
        aria-busy={isLoading}
      >
        {showSkeleton && <ListSkeletonRows rows={4} />}

        {!showSkeleton && error && users.length === 0 && (
          <ErrorState
            title="Registration requests could not be loaded"
            message={error.message}
            onRetry={onRetry}
          />
        )}

        {!showSkeleton && showEmpty && (
          <>
            {hasFilters ? (
              <EmptyState
                icon={SearchIcon}
                title="No requests match your filters"
                description="Try a different name, email or role combination."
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
                title="No registration requests"
                description="New access requests will appear here for review."
              />
            )}
          </>
        )}

        {!showSkeleton && !error && users.length > 0 && (
          <ul className="divide-y divide-[#E3E1F1]/60">
            {users.map((user) => (
              <li
                key={user.id}
                className="flex flex-col gap-3 px-4 py-4 transition-colors hover:bg-[#FAF9FD]/70 sm:flex-row sm:items-center sm:justify-between sm:px-6"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-[#E9E2FB] bg-[#F4F0FD] text-xs font-bold text-[#6D4FD3]">
                    {getInitials(user.full_name)}
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-[#0F1222]">
                      {user.full_name}
                    </p>
                    <p className="truncate text-xs text-[#5B607A]">
                      {user.email}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#5B607A]">
                      Requested {formatDate(user.created_at)}
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2 sm:justify-end">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => onReject(user)}
                    className="flex-1 sm:flex-none"
                  >
                    <CloseIcon size={14} strokeWidth={2.4} />
                    Reject
                  </Button>
                  <Button
                    type="button"
                    variant="primary"
                    size="sm"
                    onClick={() => onApprove(user)}
                    className="flex-1 sm:flex-none"
                  >
                    <CheckIcon size={14} strokeWidth={2.6} />
                    Approve
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}

        {error && users.length > 0 && (
          <div className="border-t border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800 sm:px-6">
            {error.message}
          </div>
        )}
      </div>

      <Pagination
        page={page}
        pageSize={pageSize}
        count={count}
        onPageChange={onPageChange}
        onPageSizeChange={onPageSizeChange}
        disabled={isLoading}
        itemLabel="requests"
      />
    </div>
  );
}
