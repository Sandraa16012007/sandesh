"use client";

import React from "react";
import { ChevronDownIcon, ChevronRightIcon } from "@/components/icons";
import { USER_PAGE_SIZE_OPTIONS } from "../constants";

export interface PaginationProps {
  page: number;
  pageSize: number;
  count: number;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (pageSize: number) => void;
  pageSizeOptions?: number[];
  disabled?: boolean;
  itemLabel?: string;
}

export function Pagination({
  page,
  pageSize,
  count,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = USER_PAGE_SIZE_OPTIONS,
  disabled = false,
  itemLabel = "users",
}: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(count / pageSize));
  const safePage = Math.min(page, totalPages);
  const start = count === 0 ? 0 : (safePage - 1) * pageSize + 1;
  const end = Math.min(safePage * pageSize, count);

  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-4 sm:px-6 py-3.5 border-t border-[#E3E1F1]/70 bg-[#FAF9FD]/50 text-xs text-[#5B607A]">
      <div className="flex items-center gap-2">
        <span>
          Showing <span className="font-semibold text-[#0F1222]">{start}</span>
          {"–"}
          <span className="font-semibold text-[#0F1222]">{end}</span> of{" "}
          <span className="font-semibold text-[#0F1222]">{count}</span>{" "}
          {itemLabel}
        </span>
      </div>

      <div className="flex items-center gap-3">
        {onPageSizeChange && (
          <label className="hidden sm:flex items-center gap-1.5">
            <span className="text-[11px]">Rows per page</span>
            <div className="relative">
              <select
                value={pageSize}
                disabled={disabled}
                onChange={(event) => onPageSizeChange(Number(event.target.value))}
                aria-label="Rows per page"
                className="appearance-none rounded-lg border border-[#E3E1F1] bg-white pl-2.5 pr-7 py-1.5 text-xs font-medium text-[#0F1222] cursor-pointer focus:outline-none focus:border-[#6D4FD3] focus:ring-2 focus:ring-[#6D4FD3]/15 disabled:opacity-50"
              >
                {pageSizeOptions.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
              <ChevronDownIcon
                size={12}
                className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[#5B607A]"
              />
            </div>
          </label>
        )}

        <div className="flex items-center gap-1.5">
          <span className="hidden sm:inline text-[11px] mr-1">
            Page <span className="font-semibold text-[#0F1222]">{safePage}</span>{" "}
            of <span className="font-semibold text-[#0F1222]">{totalPages}</span>
          </span>
          <button
            type="button"
            onClick={() => onPageChange(safePage - 1)}
            disabled={disabled || safePage <= 1}
            aria-label="Previous page"
            className="inline-flex items-center justify-center h-8 w-8 rounded-lg border border-[#E3E1F1] bg-white text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <ChevronRightIcon size={15} className="rotate-180" />
          </button>
          <button
            type="button"
            onClick={() => onPageChange(safePage + 1)}
            disabled={disabled || safePage >= totalPages}
            aria-label="Next page"
            className="inline-flex items-center justify-center h-8 w-8 rounded-lg border border-[#E3E1F1] bg-white text-[#5B607A] hover:text-[#0F1222] hover:bg-[#F4F3FB] transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <ChevronRightIcon size={15} />
          </button>
        </div>
      </div>
    </div>
  );
}
