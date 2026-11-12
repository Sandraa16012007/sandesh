"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";

import { AuthGate } from "@/components/auth/AuthGate";
import { Can } from "@/components/auth";
import { AppShell } from "@/components/layout/app-shell";
import {
  AlertTriangleIcon,
  LoaderIcon,
  PlusIcon,
  RefreshIcon,
} from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { useDebouncedValue } from "@/hooks";
import { useAppSelector } from "@/lib/store";
import { hasPermission } from "@/lib/permissions";
import { useCampaigns } from "@/features/campaigns/hooks";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { Pagination } from "@/features/users/components/pagination";
import {
  inputClasses,
  SelectField,
} from "@/features/users/components/form-controls";
import { formatDate } from "@/features/users/utils";
import {
  CAMPAIGN_CATEGORIES,
  CAMPAIGN_PAGE_SIZE_OPTIONS,
  CAMPAIGN_STATUSES,
  CAMPAIGN_STATUS_BADGE_VARIANT,
} from "@/features/campaigns/constants";
import type { CampaignParams } from "@/types/campaigns";

function toIsoStart(date: string): string | undefined {
  if (!date) return undefined;
  return new Date(`${date}T00:00:00+05:30`).toISOString();
}

function toIsoEnd(date: string): string | undefined {
  if (!date) return undefined;
  return new Date(`${date}T23:59:59+05:30`).toISOString();
}

export default function CampaignListPage() {
  const user = useAppSelector((state) => state.auth.user);
  const canCreate = hasPermission(user, "campaigns.create");

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [startFrom, setStartFrom] = useState("");
  const [startTo, setStartTo] = useState("");
  const [onlyMine, setOnlyMine] = useState(false);

  const debouncedSearch = useDebouncedValue(search, 400);

  const params = useMemo<CampaignParams>(() => {
    const next: CampaignParams = { page, page_size: pageSize };
    if (debouncedSearch.trim()) next.search = debouncedSearch.trim();
    if (status) next.status = status;
    if (category) next.category = category;
    const from = toIsoStart(startFrom);
    const to = toIsoEnd(startTo);
    if (from) next.start_from = from;
    if (to) next.start_to = to;
    if (onlyMine && user?.id) next.created_by = user.id;
    return next;
  }, [
    page,
    pageSize,
    debouncedSearch,
    status,
    category,
    startFrom,
    startTo,
    onlyMine,
    user,
  ]);

  const { campaigns, count, isLoading, isRefreshing, error, refresh } =
    useCampaigns(params);

  const hasFilters =
    Boolean(debouncedSearch) ||
    Boolean(status) ||
    Boolean(category) ||
    Boolean(startFrom) ||
    Boolean(startTo) ||
    onlyMine;

  return (
    <AuthGate permission="campaigns.view">
      <AppShell title="Campaigns" breadcrumb="Workspace / Campaigns">
        <div className="space-y-6 pb-12">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                Campaigns
              </h1>
              <p className="mt-1 text-sm text-[#5B607A]">
                Plan, review and approve targeted communications across channels.
              </p>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-2 self-start sm:self-auto">
              <button
                type="button"
                onClick={refresh}
                disabled={isLoading || isRefreshing}
                className="inline-flex items-center gap-2 rounded-xl border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB] disabled:opacity-40"
              >
                <RefreshIcon size={16} strokeWidth={2.4} />
                Refresh
              </button>
              <Can permission="campaigns.create">
                <Link
                  href="/campaigns/new"
                  className="inline-flex items-center gap-2 rounded-xl bg-[#6D4FD3] px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-[#5B3FBD] active:scale-95"
                >
                  <PlusIcon size={17} strokeWidth={2.4} />
                  New campaign
                </Link>
              </Can>
            </div>
          </div>

          {error && (
            <InlineAlert tone="error" title="Could not load campaigns">
              {error.message}
            </InlineAlert>
          )}

          <div className="rounded-lg border border-[#E3E1F1] bg-white p-4 shadow-xs">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
              <div className="lg:col-span-4">
                <label
                  htmlFor="campaign-search"
                  className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]"
                >
                  Search
                </label>
                <input
                  id="campaign-search"
                  type="search"
                  value={search}
                  onChange={(event) => {
                    setSearch(event.target.value);
                    setPage(1);
                  }}
                  placeholder="Title or campaign code…"
                  className={inputClasses()}
                />
              </div>
              <div className="lg:col-span-2">
                <label
                  htmlFor="campaign-status"
                  className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]"
                >
                  Status
                </label>
                <SelectField
                  id="campaign-status"
                  value={status}
                  onChange={(event) => {
                    setStatus(event.target.value);
                    setPage(1);
                  }}
                  placeholder="All statuses"
                  options={CAMPAIGN_STATUSES}
                />
              </div>
              <div className="lg:col-span-3">
                <label
                  htmlFor="campaign-category"
                  className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]"
                >
                  Category
                </label>
                <SelectField
                  id="campaign-category"
                  value={category}
                  onChange={(event) => {
                    setCategory(event.target.value);
                    setPage(1);
                  }}
                  placeholder="All categories"
                  options={CAMPAIGN_CATEGORIES}
                />
              </div>
              <div className="lg:col-span-3">
                <label
                  htmlFor="campaign-start-from"
                  className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]"
                >
                  Starts from
                </label>
                <input
                  id="campaign-start-from"
                  type="date"
                  value={startFrom}
                  onChange={(event) => {
                    setStartFrom(event.target.value);
                    setPage(1);
                  }}
                  className={inputClasses()}
                />
              </div>
              <div className="lg:col-span-3">
                <label
                  htmlFor="campaign-start-to"
                  className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]"
                >
                  Starts before
                </label>
                <input
                  id="campaign-start-to"
                  type="date"
                  value={startTo}
                  onChange={(event) => {
                    setStartTo(event.target.value);
                    setPage(1);
                  }}
                  className={inputClasses()}
                />
              </div>
              <div className="flex items-end lg:col-span-3">
                <label className="inline-flex min-h-[42px] w-full cursor-pointer items-center gap-2 rounded-xl border border-[#E3E1F1] bg-white px-3.5 text-sm text-[#0F1222]">
                  <input
                    type="checkbox"
                    checked={onlyMine}
                    onChange={(event) => {
                      setOnlyMine(event.target.checked);
                      setPage(1);
                    }}
                    className="h-4 w-4 rounded border-[#C3C0D6] text-[#6D4FD3] focus:ring-[#6D4FD3]/30"
                  />
                  Only my campaigns
                </label>
              </div>
              <div className="flex items-end lg:col-span-2">
                <button
                  type="button"
                  onClick={() => {
                    setSearch("");
                    setStatus("");
                    setCategory("");
                    setStartFrom("");
                    setStartTo("");
                    setOnlyMine(false);
                    setPage(1);
                  }}
                  disabled={!hasFilters}
                  className="inline-flex min-h-[42px] w-full items-center justify-center rounded-xl border border-[#E3E1F1] bg-white px-3 text-sm font-semibold text-[#5B607A] transition-colors hover:bg-[#F4F3FB] disabled:opacity-40"
                >
                  Clear
                </button>
              </div>
            </div>
          </div>

          <div className="overflow-hidden rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-[#FAF9FD]">
                    <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:px-6">
                      Campaign
                    </th>
                    <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:px-6">
                      Category
                    </th>
                    <th className="hidden px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] md:table-cell sm:px-6">
                      Segment
                    </th>
                    <th className="hidden px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] lg:table-cell sm:px-6">
                      Start
                    </th>
                    <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:px-6">
                      Status
                    </th>
                    <th className="hidden px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] xl:table-cell sm:px-6">
                      Created by
                    </th>
                    <th className="px-4 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:px-6">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E3E1F1]/60">
                  {isLoading ? (
                    <tr>
                      <td colSpan={7} className="px-6 py-12 text-center">
                        <div className="flex flex-col items-center gap-2">
                          <LoaderIcon
                            size={24}
                            className="animate-spin text-[#6D4FD3]"
                          />
                          <p className="text-xs text-[#5B607A]">
                            Loading campaigns…
                          </p>
                        </div>
                      </td>
                    </tr>
                  ) : campaigns.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-6 py-14 text-center">
                        <div className="flex flex-col items-center gap-2">
                          <AlertTriangleIcon
                            size={28}
                            className="text-[#9EA2B8]"
                          />
                          <p className="text-sm font-semibold text-[#0F1222]">
                            {hasFilters
                              ? "No campaigns match these filters"
                              : "No campaigns yet"}
                          </p>
                          <p className="max-w-md text-xs text-[#5B607A]">
                            {hasFilters
                              ? "Try clearing the filters or searching for a different campaign."
                              : "Create your first campaign to start planning a targeted communication."}
                          </p>
                          {canCreate && !hasFilters && (
                            <Link
                              href="/campaigns/new"
                              className="mt-2 inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#6D4FD3] transition-colors hover:bg-[#F4F3FB]"
                            >
                              <PlusIcon size={16} strokeWidth={2.4} />
                              Create campaign
                            </Link>
                          )}
                        </div>
                      </td>
                    </tr>
                  ) : (
                    campaigns.map((campaign) => (
                      <tr
                        key={campaign.id}
                        className="transition-colors hover:bg-[#F4F3FB]/40"
                      >
                        <td className="px-4 py-4 sm:px-6">
                          <Link
                            href={`/campaigns/${campaign.id}`}
                            className="font-semibold text-[#0F1222] transition-colors hover:text-[#6D4FD3]"
                          >
                            {campaign.title}
                          </Link>
                          <p className="mt-0.5 text-[11px] text-[#5B607A]">
                            {campaign.code}
                          </p>
                        </td>
                        <td className="px-4 py-4 text-[#5B607A] sm:px-6">
                          {campaign.category_display || campaign.category}
                        </td>
                        <td className="hidden px-4 py-4 text-[#5B607A] md:table-cell sm:px-6">
                          {campaign.segment_name || "—"}
                        </td>
                        <td className="hidden px-4 py-4 text-[#5B607A] lg:table-cell sm:px-6">
                          {formatDate(campaign.start_at)}
                        </td>
                        <td className="px-4 py-4 sm:px-6">
                          <Badge
                            variant={
                              CAMPAIGN_STATUS_BADGE_VARIANT[campaign.status] ||
                              "neutral"
                            }
                          >
                            {campaign.status_display || campaign.status}
                          </Badge>
                        </td>
                        <td className="hidden px-4 py-4 text-[#5B607A] xl:table-cell sm:px-6">
                          {campaign.created_by_name || "—"}
                        </td>
                        <td className="px-4 py-4 text-right sm:px-6">
                          <Link
                            href={`/campaigns/${campaign.id}`}
                            className="text-xs font-semibold text-[#6D4FD3] transition-colors hover:text-[#5B3FBD]"
                          >
                            View
                          </Link>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <Pagination
              page={page}
              pageSize={pageSize}
              count={count}
              pageSizeOptions={CAMPAIGN_PAGE_SIZE_OPTIONS}
              itemLabel="campaigns"
              onPageChange={setPage}
              onPageSizeChange={(size) => {
                setPageSize(size);
                setPage(1);
              }}
              disabled={isLoading || isRefreshing}
            />
          </div>
        </div>
      </AppShell>
    </AuthGate>
  );
}
