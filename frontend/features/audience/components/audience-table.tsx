"use client";

import React from "react";
import Link from "next/link";
import { ChevronDownIcon, SearchIcon, UsersIcon } from "@/components/icons";
import type { ParsedApiError } from "@/lib/api-error";
import type { AudienceMemberListItem } from "@/types/audience";
import {
  EmptyState,
  ErrorState,
  TableSkeletonRows,
} from "@/features/users/components/table-states";
import { AudienceStatusBadge, OptOutBadge } from "./audience-badges";
import { formatLocation, getInitials } from "../utils";
import { getGenderLabel } from "../constants";

export interface AudienceTableProps {
  members: AudienceMemberListItem[];
  isLoading: boolean;
  isRefreshing: boolean;
  error: ParsedApiError | null;
  hasFilters: boolean;
  ordering: string;
  canWrite: boolean;
  onOrderingChange: (ordering: string) => void;
  onRetry: () => void;
  onClearFilters: () => void;
}

function SortHeader({
  field,
  label,
  ordering,
  onOrderingChange,
  className = "",
}: {
  field: string;
  label: string;
  ordering: string;
  onOrderingChange: (ordering: string) => void;
  className?: string;
}) {
  const active = ordering.replace(/^-/, "") === field;
  const descending = ordering.startsWith("-");

  return (
    <th className={`px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] ${className}`}>
      <button
        type="button"
        onClick={() =>
          onOrderingChange(active && !descending ? `-${field}` : field)
        }
        className="inline-flex items-center gap-1 transition-colors hover:text-[#6D4FD3] cursor-pointer"
        aria-label={`Sort by ${label}`}
        aria-pressed={active}
      >
        {label}
        <ChevronDownIcon
          size={12}
          className={`transition-transform ${
            active ? "text-[#6D4FD3]" : "text-[#C3C0D6]"
          } ${active && !descending ? "rotate-180" : ""}`}
        />
      </button>
    </th>
  );
}

export function AudienceTable({
  members,
  isLoading,
  isRefreshing,
  error,
  hasFilters,
  ordering,
  canWrite,
  onOrderingChange,
  onRetry,
  onClearFilters,
}: AudienceTableProps) {
  const showSkeleton = isLoading && members.length === 0;
  const showEmpty = !isLoading && !error && members.length === 0;

  return (
    <div
      className={`relative overflow-x-auto transition-opacity ${
        isRefreshing ? "opacity-60" : ""
      }`}
      aria-busy={isLoading}
    >
      <table className="w-full min-w-[960px] border-collapse text-left">
        <thead>
          <tr className="border-b border-[#E3E1F1]/70 bg-[#FAF9FD]">
            <SortHeader
              field="full_name"
              label="Name"
              ordering={ordering}
              onOrderingChange={onOrderingChange}
              className="sm:pl-6"
            />
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Contact
            </th>
            <SortHeader
              field="state"
              label="Location"
              ordering={ordering}
              onOrderingChange={onOrderingChange}
            />
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Language
            </th>
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Profile
            </th>
            <SortHeader
              field="date_of_birth"
              label="Age"
              ordering={ordering}
              onOrderingChange={onOrderingChange}
            />
            <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
              Status
            </th>
            <SortHeader
              field="created_at"
              label="Added"
              ordering={ordering}
              onOrderingChange={onOrderingChange}
            />
            <th className="px-4 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:pr-6">
              Actions
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#E3E1F1]/50 text-xs">
          {showSkeleton && <TableSkeletonRows rows={5} columns={9} />}

          {!showSkeleton && error && members.length === 0 && (
            <tr>
              <td colSpan={9}>
                <ErrorState
                  title="Audience could not be loaded"
                  message={error.message}
                  onRetry={onRetry}
                />
              </td>
            </tr>
          )}

          {!showSkeleton && showEmpty && (
            <tr>
              <td colSpan={9}>
                {hasFilters ? (
                  <EmptyState
                    icon={SearchIcon}
                    title="No audience members match your filters"
                    description="Try a different search term or clear the filters to see everyone."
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
                    title="No audience members yet"
                    description="Add a recipient or import a CSV to get started."
                    action={
                      canWrite ? (
                        <Link
                          href="/audience/new"
                          className="inline-flex items-center gap-1.5 rounded-xl bg-[#6D4FD3] px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#5B3FBD]"
                        >
                          Add Audience
                        </Link>
                      ) : null
                    }
                  />
                )}
              </td>
            </tr>
          )}

          {!showSkeleton &&
            !error &&
            members.map((member) => (
              <tr
                key={member.id}
                className="group transition-colors hover:bg-[#FAF9FD]/80"
              >
                <td className="px-4 py-3.5 sm:pl-6">
                  <div className="flex items-center gap-3">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#E9E2FB] bg-[#F4F0FD] text-[11px] font-bold text-[#6D4FD3]">
                      {getInitials(member.full_name)}
                    </div>
                    <div className="min-w-0">
                      <Link
                        href={`/audience/${member.id}`}
                        className="block truncate font-semibold text-[#0F1222] transition-colors group-hover:text-[#6D4FD3]"
                      >
                        {member.full_name}
                      </Link>
                      <p className="mt-0.5 truncate text-[11px] text-[#5B607A]">
                        {getGenderLabel(member.gender)}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3.5">
                  <div className="max-w-[220px] space-y-0.5">
                    <p className="truncate text-[#0F1222]">
                      {member.email ?? "No email"}
                    </p>
                    <p className="truncate text-[11px] text-[#5B607A]">
                      {member.phone ?? "No phone"}
                    </p>
                  </div>
                </td>
                <td className="px-4 py-3.5 text-[#5B607A]">
                  <span className="block max-w-[200px] truncate">
                    {formatLocation(member)}
                  </span>
                </td>
                <td className="whitespace-nowrap px-4 py-3.5 text-[#5B607A]">
                  {member.preferred_language?.name ?? "—"}
                </td>
                <td className="px-4 py-3.5 text-[#5B607A]">
                  <p className="max-w-[160px] truncate">
                    {member.occupation?.name ?? "—"}
                  </p>
                  <p className="max-w-[160px] truncate text-[11px]">
                    {member.department?.name || member.organization_name || "—"}
                  </p>
                </td>
                <td className="whitespace-nowrap px-4 py-3.5 font-medium text-[#0F1222]">
                  {member.age ?? "—"}
                </td>
                <td className="px-4 py-3.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <AudienceStatusBadge isActive={member.is_active} />
                    <OptOutBadge isUnsubscribed={member.is_unsubscribed} />
                  </div>
                </td>
                <td className="whitespace-nowrap px-4 py-3.5 text-[#5B607A]">
                  {new Date(member.created_at).toLocaleDateString("en-IN", {
                    day: "2-digit",
                    month: "short",
                    year: "numeric",
                  })}
                </td>
                <td className="px-4 py-3.5 text-right sm:pr-6">
                  <Link
                    href={`/audience/${member.id}`}
                    className="inline-flex items-center rounded-lg border border-[#E3E1F1] bg-white px-3 py-1.5 text-[11px] font-semibold text-[#6D4FD3] transition-colors hover:border-[#6D4FD3]/40 hover:bg-[#F5F3FF]"
                  >
                    View
                  </Link>
                </td>
              </tr>
            ))}
        </tbody>
      </table>

      {error && members.length > 0 && (
        <div className="border-t border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800 sm:px-6">
          {error.message}
        </div>
      )}
    </div>
  );
}
