"use client";

import React from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { Can } from "@/components/auth";
import { UsersIcon, PlusIcon } from "@/components/icons";
import { useAppSelector } from "@/lib/store";
import {
  KPICards,
  AudienceGrowthChart,
  AudienceLanguageChart,
  AudienceStateChart,
  CampaignOverviewChart,
  RecentCampaignsTable,
  PendingApprovalsCard,
} from "@/features/dashboard/components";

export default function DashboardPage() {
  const user = useAppSelector((state) => state.auth.user);
  const firstName = user?.full_name?.split(" ")[0] || "there";

  return (
    <AuthGate>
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

          {/* 1. 5 KPI Cards Row */}
          <KPICards />

          {/* 2. 2x2 Visual Cards Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Row 1 */}
            <AudienceGrowthChart />
            <AudienceLanguageChart />

            {/* Row 2 */}
            <AudienceStateChart />
            <CampaignOverviewChart />
          </div>

          {/* 3. Bottom Section: Recent Campaigns (67%) + Pending Approvals (33%) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-8 flex flex-col">
              <RecentCampaignsTable className="h-full" />
            </div>
            <div className="lg:col-span-4 flex flex-col">
              <PendingApprovalsCard className="h-full" />
            </div>
          </div>
        </div>
      </AppShell>
    </AuthGate>
  );
}
