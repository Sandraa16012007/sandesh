"use client";

import React from "react";
import { Can } from "@/components/auth";
import {
  UsersIcon,
  CampaignsIcon,
  TemplatesIcon,
  ShieldAlertIcon,
} from "@/components/icons";
import type { DashboardSummaryResponse } from "@/types/dashboard";

export interface KPICardsProps {
  summary: DashboardSummaryResponse;
  className?: string;
}

export const KPICards: React.FC<KPICardsProps> = ({
  summary,
  className = "",
}) => {
  const audience = summary.audience.total;
  const approvedCampaigns = summary.campaigns.by_status.APPROVED;
  const templates = summary.templates.total;
  const pendingApprovalsCount = summary.pending_user_approval_count ?? summary.awaiting_approval?.length ?? 0;

  return (
    <section aria-label="Dashboard KPIs"
      className={`grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 ${className}`}
    >
      {/* 1. TOTAL AUDIENCE — live count from the API */}
      <div className="bg-white border border-[#E3E1F1] rounded-2xl p-5 shadow-xs hover:border-[#6D4FD3]/30 hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 group">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
            Total Audience
          </span>
          <div className="h-9 w-9 rounded-xl bg-[#F5F3FF] text-[#6D4FD3] flex items-center justify-center group-hover:scale-110 transition-transform duration-200">
            <UsersIcon size={18} strokeWidth={2.2} />
          </div>
        </div>
        <div className="mt-3">
          <span className="text-3xl font-bold tracking-tight text-[#0F1222]">
            {audience.toLocaleString()}
          </span>
        </div>
        <div className="mt-3 text-[11px] text-[#5B607A]">
          Recipients in the audience database
        </div>
      </div>

      {/* 2. ACTIVE CAMPAIGNS — live count from the API */}
      <div className="bg-white border border-[#E3E1F1] rounded-2xl p-5 shadow-xs hover:border-[#6D4FD3]/30 hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 group">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
            Approved Campaigns
          </span>
          <div className="h-9 w-9 rounded-xl bg-[#E0F7FA] text-[#0284C7] flex items-center justify-center group-hover:scale-110 transition-transform duration-200">
            <CampaignsIcon size={18} strokeWidth={2.2} />
          </div>
        </div>
        <div className="mt-3">
          <span className="text-3xl font-bold tracking-tight text-[#0F1222]">
            {approvedCampaigns.toLocaleString()}
          </span>
        </div>
        <div className="mt-3 text-[11px] text-[#5B607A]">
          Campaigns with approved copy
        </div>
      </div>

      {/* 3. MESSAGE TEMPLATES — live count from the API */}
      <div className="bg-white border border-[#E3E1F1] rounded-2xl p-5 shadow-xs hover:border-[#6D4FD3]/30 hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 group">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
            Message Templates
          </span>
          <div className="h-9 w-9 rounded-xl bg-[#F5F3FF] text-[#8F72E8] flex items-center justify-center group-hover:scale-110 transition-transform duration-200">
            <TemplatesIcon size={18} strokeWidth={2.2} />
          </div>
        </div>
        <div className="mt-3">
          <span className="text-3xl font-bold tracking-tight text-[#0F1222]">
            {templates}
          </span>
        </div>
        <div className="mt-3 text-[11px] text-[#5B607A]">
          Reusable message templates
        </div>
      </div>

      {/* 4. PENDING APPROVALS — administrator only */}
      <Can permission="users.manage">
        <div className="bg-white border border-[#E3E1F1] rounded-2xl p-5 shadow-xs hover:border-[#6D4FD3]/30 hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 group">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
              Pending Approvals
            </span>
            <div className="h-9 w-9 rounded-xl bg-[#FEE2E2] text-[#DC2626] flex items-center justify-center group-hover:scale-110 transition-transform duration-200">
              <ShieldAlertIcon size={18} strokeWidth={2.2} />
            </div>
          </div>
          <div className="mt-3">
            <span className="text-3xl font-bold tracking-tight text-[#0F1222]">
              {pendingApprovalsCount}
            </span>
          </div>
          <div className="mt-3 text-[11px] text-[#5B607A]">
            Registrations awaiting administrator approval
          </div>
        </div>
      </Can>
    </section>
  );
};
