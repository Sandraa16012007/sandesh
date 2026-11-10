"use client";

import React from "react";
import { SearchIcon } from "@/components/icons";
import type { UserRole, UserStatus } from "@/types/users";
import {
  USER_ROLE_OPTIONS,
  USER_STATUS_OPTIONS,
} from "../constants";
import { SelectField } from "./form-controls";

export interface UserFiltersProps {
  search: string;
  onSearchChange: (value: string) => void;
  role: UserRole | "";
  onRoleChange: (value: UserRole | "") => void;
  status: UserStatus | "";
  onStatusChange: (value: UserStatus | "") => void;
  onClear: () => void;
  isRefreshing?: boolean;
}

export function UserFilters({
  search,
  onSearchChange,
  role,
  onRoleChange,
  status,
  onStatusChange,
  onClear,
  isRefreshing = false,
}: UserFiltersProps) {
  const hasFilters = Boolean(search || role || status);

  return (
    <div className="flex flex-col gap-3 border-b border-[#E3E1F1]/70 p-4 sm:p-5 lg:flex-row lg:items-center">
      <div className="relative flex-1 min-w-0">
        <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-[#5B607A]">
          <SearchIcon size={16} />
        </div>
        <input
          type="search"
          value={search}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder="Search by name or email"
          aria-label="Search users by name or email"
          className="w-full rounded-xl border border-[#E3E1F1] bg-white py-2.5 pl-9 pr-3 text-sm text-[#0F1222] placeholder:text-[#9EA2B8] transition-colors focus:border-[#6D4FD3] focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20"
        />
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:flex sm:items-center">
        <div className="w-full sm:w-44">
          <SelectField
            aria-label="Filter by role"
            value={role}
            placeholder="All roles"
            options={USER_ROLE_OPTIONS}
            onChange={(event) =>
              onRoleChange(event.target.value as UserRole | "")
            }
          />
        </div>
        <div className="w-full sm:w-44">
          <SelectField
            aria-label="Filter by status"
            value={status}
            placeholder="All statuses"
            options={USER_STATUS_OPTIONS}
            onChange={(event) =>
              onStatusChange(event.target.value as UserStatus | "")
            }
          />
        </div>
        {hasFilters && (
          <button
            type="button"
            onClick={onClear}
            className="col-span-2 inline-flex h-[42px] items-center justify-center rounded-xl border border-[#E3E1F1] bg-white px-3 text-xs font-semibold text-[#5B607A] transition-colors hover:border-[#6D4FD3]/40 hover:text-[#6D4FD3] sm:col-span-1 cursor-pointer"
          >
            Clear
          </button>
        )}
      </div>

      {isRefreshing && (
        <span
          className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#6D4FD3]"
          role="status"
        >
          <span className="h-3 w-3 animate-spin rounded-full border-2 border-[#6D4FD3]/30 border-t-[#6D4FD3]" />
          Updating…
        </span>
      )}
    </div>
  );
}
