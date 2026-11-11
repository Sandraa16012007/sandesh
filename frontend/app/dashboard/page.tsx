"use client";

import React from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { Can } from "@/components/auth";
import { InfoIcon } from "@/components/icons";
import { UsersIcon, PlusIcon } from "@/components/icons";
import { useAppSelector } from "@/lib/store";
import { usePermission } from "@/hooks/usePermission";
import {
  KPICards,
  AudienceGrowthChart,
  AudienceLanguageChart,
  AudienceStateChart,
  CampaignOverviewChart,
  RecentCampaignsTable,
  PendingApprovalsCard,
} from "@/features/dashboard/components";
import { useDashboardSummary } from "@/features/dashboard/hooks/useDashboardSummary";

export default function DashboardPage() {
  return (
    <AuthGate>
      <DashboardContent />
    </AuthGate>
  );
}

/**
 * All dashboard data fetching lives inside the AuthGate boundary so that no
 * API request can fire before the session bootstrap has restored the access
 * token (which previously raced the refresh cookie rotation on reload).
 */
function DashboardContent() {
  const user = useAppSelector((state) => state.auth.user);
  const canManageUsers = usePermission("users.manage");
  const firstName = user?.full_name?.split(" ")[0] || "there";
  const { data: summary, error, isLoading, refetch } =
    useDashboardSummary();

  return (
    <AppShell title="Dashboard" breadcrumb="Overview">
        <div className="space-y-6 pb-12">
          {/* Top Greeting Section */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0F1222]">
                Good morning, {firstName}
              </h1>
              <p className="text-sm text-[#5B607A] mt-1">
                Here is an overview of your communication workspace.
              </p>
            </div>

            <div className="flex items-center gap-3 shrink-0">
              {/* Manage Audience Button — visible to all with audience.view */}
              <Can permission="audience.view">
                <Link
                  href="/audience"
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-[#6D4FD3] text-[#6D4FD3] bg-white hover:bg-[#F5F3FF] text-sm font-semibold transition-all duration-150 shadow-2xs active:scale-95"
                >
                  <UsersIcon size={18} strokeWidth={2.2} />
                  Manage Audience
                </Link>
              </Can>

              {/* + Create Campaign Button — requires campaigns.create */}
              <Can permission="campaigns.create">
                <Link
                  href="/campaigns/create"
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#6D4FD3] hover:bg-[#5B3FBD] text-white text-sm font-semibold transition-all duration-150 shadow-2xs active:scale-95"
                >
                  <PlusIcon size={18} strokeWidth={2.5} />
                  Create Campaign
                </Link>
              </Can>
            </div>
          </div>

          {/* Data disclosure: live API metrics vs illustrative visuals */}
          <div className="rounded-xl border border-[#E9E2FB] bg-[#F5F3FF] px-4 py-3 text-xs text-[#6D4FD3] flex items-center gap-2">
            <InfoIcon size={14} />
            <span>
              KPI counts are live figures from the workspace API. Charts and
              the campaign list show illustrative Milestone 1 placeholder data
              until the corresponding modules store records.
            </span>
          </div>

          {/* 1. KPI Cards Row — live API metrics */}
          {!isLoading && !error ? (
            <KPICards summary={summary} />
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {[1, 2, 3, 4].map((i) => (
                <div
                  key={i}
                  className="h-48 rounded-2xl border border-[#E3E1F1] bg-white animate-pulse"
                />
              ))}
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
              Dashboard metrics could not be loaded: {error.message}
            </div>
          )}

          {/* 2. 2x2 Visual Cards Grid (illustrative placeholders) */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Row 1 */}
            <AudienceGrowthChart />
            <AudienceLanguageChart />

            {/* Row 2 */}
            <AudienceStateChart />
            <CampaignOverviewChart />
          </div>

          {/* 3. Bottom Section: Recent Campaigns (live) + Pending Approvals (admin only) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div
              className={`${
                canManageUsers ? "lg:col-span-8" : "lg:col-span-12"
              } flex flex-col`}
            >
              {!isLoading && !error ? (
                <RecentCampaignsTable
                  className="h-full"
                  campaigns={summary?.recent_campaigns ?? []}
                />
              ) : (
                <div className="h-full rounded-2xl border border-[#E3E1F1] bg-white animate-pulse" />
              )}
            </div>
            {canManageUsers && (
              <div className="lg:col-span-4 flex flex-col">
                {!isLoading && !error ? (
                  <PendingApprovalsCard
                    className="h-full"
                    approvals={summary?.awaiting_approval ?? []}
                  />
                ) : (
                  <div className="h-full rounded-2xl border border-[#E3E1F1] bg-white animate-pulse" />
                )}
              </div>
            )}
          </div>

          {!isLoading && !error && refetch && (
            <button
              type="button"
              onClick={refetch}
              className="text-xs text-[#6D4FD3] hover:text-[#5B3FBD] underline underline-offset-4"
              aria-label="Refresh dashboard metrics"
            >
              Refresh metrics
            </button>
          )}
        </div>
    </AppShell>
  );
}
