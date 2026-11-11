"use client";

import React, { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import { PlusIcon, DownloadIcon } from "@/components/icons";
import { Pagination } from "@/features/users/components/pagination";
import { useDebouncedValue } from "@/hooks";
import { useAppSelector } from "@/lib/store";
import { useIsReadOnly } from "@/hooks";
import type { AudienceMemberParams } from "@/types/audience";
import { AUDIENCE_PAGE_SIZE_OPTIONS } from "../constants";
import { useAudienceList } from "../hooks/useAudience";
import { useAudienceMasters, useDistricts } from "../hooks/useAudienceMasters";
import {
  AudienceFilters,
  type AudienceFilterValue,
} from "./audience-filters";
import { AudienceStatsCards } from "./audience-stats";
import { AudienceTable } from "./audience-table";

const EMPTY_FILTERS: AudienceFilterValue = {
  search: "",
  gender: "",
  language: "",
  state: "",
  district: "",
  occupation: "",
  department: "",
  status: "",
  optOut: "",
  ageMin: "",
  ageMax: "",
};

export function AudienceView() {
  const user = useAppSelector((state) => state.auth.user);
  const isReadOnly = useIsReadOnly("audience");
  const canWrite = Boolean(user?.permissions?.includes("audience.write"));

  const [filters, setFilters] = useState<AudienceFilterValue>(EMPTY_FILTERS);
  const debouncedSearch = useDebouncedValue(filters.search, 400);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [ordering, setOrdering] = useState("-created_at");

  const { masters } = useAudienceMasters();
  const { districts } = useDistricts(filters.state);

  const params = useMemo<AudienceMemberParams>(() => {
    const next: AudienceMemberParams = {
      page,
      page_size: pageSize,
      ordering,
    };
    if (debouncedSearch.trim()) next.search = debouncedSearch.trim();
    if (filters.gender) next.gender = filters.gender as AudienceMemberParams["gender"];
    if (filters.language) next.language = filters.language;
    if (filters.state) next.state = filters.state;
    if (filters.district) next.district = filters.district;
    if (filters.occupation) next.occupation = filters.occupation;
    if (filters.department) next.department = filters.department;
    if (filters.status) next.is_active = filters.status;
    if (filters.optOut) next.is_unsubscribed = filters.optOut;
    if (filters.ageMin) next.age_min = filters.ageMin;
    if (filters.ageMax) next.age_max = filters.ageMax;
    return next;
  }, [
    page,
    pageSize,
    ordering,
    debouncedSearch,
    filters.gender,
    filters.language,
    filters.state,
    filters.district,
    filters.occupation,
    filters.department,
    filters.status,
    filters.optOut,
    filters.ageMin,
    filters.ageMax,
  ]);

  const handleOutOfRange = useCallback(() => setPage(1), []);
  const { data, stats, isLoading, isRefreshing, error, refresh } =
    useAudienceList(params, { onOutOfRange: handleOutOfRange });

  const members = useMemo(() => data?.results ?? [], [data]);
  const count = data?.count ?? 0;

  const hasFilters = Boolean(
    filters.search ||
      filters.gender ||
      filters.language ||
      filters.state ||
      filters.district ||
      filters.occupation ||
      filters.department ||
      filters.status ||
      filters.optOut ||
      filters.ageMin ||
      filters.ageMax
  );

  const handleFilterChange = (patch: Partial<AudienceFilterValue>) => {
    setFilters((prev) => ({ ...prev, ...patch }));
    setPage(1);
  };

  const handleClearFilters = () => {
    setFilters(EMPTY_FILTERS);
    setPage(1);
  };

  return (
    <AppShell title="Audience" breadcrumb="Workspace / Audience">
      <div className="space-y-6 pb-12">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                Audience
              </h1>
              {isReadOnly && (
                <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-600">
                  Read-only
                </span>
              )}
            </div>
            <p className="mt-1 text-sm text-[#5B607A]">
              Manage the people your campaigns are designed to reach.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2 self-start sm:self-auto">
            <Can permission="audience.write">
              <Link
                href="/audience/new"
                className="inline-flex items-center gap-2 rounded-xl bg-[#6D4FD3] px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-[#5B3FBD] active:scale-95"
              >
                <PlusIcon size={17} strokeWidth={2.4} />
                Add Audience
              </Link>
            </Can>
            <Can permission="audience.import">
              <Link
                href="/audience/import"
                className="inline-flex items-center gap-2 rounded-xl border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
              >
                <DownloadIcon size={16} />
                Import CSV
              </Link>
            </Can>
            <Link
              href="/audience/imports"
              className="inline-flex items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold text-[#6D4FD3] transition-colors hover:bg-[#F4F3FB]"
            >
              Import history
            </Link>
          </div>
        </div>

        {isReadOnly && (
          <div className="rounded-xl border border-[#E9E2FB] bg-[#F5F3FF] px-4 py-3 text-xs text-[#6D4FD3]">
            You have read-only access. Contact details are masked for the
            Communication Team role.
          </div>
        )}

        <AudienceStatsCards stats={stats} isLoading={isLoading} />

        <div className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
          <AudienceFilters
            value={filters}
            onChange={handleFilterChange}
            onClear={handleClearFilters}
            masters={masters}
            districts={districts}
            isRefreshing={isRefreshing}
          />
          <AudienceTable
            members={members}
            isLoading={isLoading}
            isRefreshing={isRefreshing}
            error={error}
            hasFilters={hasFilters}
            ordering={ordering}
            canWrite={canWrite}
            onOrderingChange={(next) => {
              setOrdering(next);
              setPage(1);
            }}
            onRetry={refresh}
            onClearFilters={handleClearFilters}
          />
          <Pagination
            page={page}
            pageSize={pageSize}
            count={count}
            pageSizeOptions={AUDIENCE_PAGE_SIZE_OPTIONS}
            itemLabel="audience members"
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setPage(1);
            }}
            disabled={isLoading}
          />
        </div>
      </div>
    </AppShell>
  );
}
