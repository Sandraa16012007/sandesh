"use client";

import React from "react";
import { KPICardData } from "@/types/dashboard";
import {
  UsersIcon,
  CampaignsIcon,
  SegmentsIcon,
  TemplatesIcon,
  ShieldAlertIcon,
  TrendingUpIcon,
} from "@/components/icons";

export interface KPICardsProps {
  // cards prop reserved for future API integration
  cards?: KPICardData[];
  className?: string;
}

export const KPICards: React.FC<KPICardsProps> = ({ className = "" }) => {
  return (
    <div
      className={`grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 ${className}`}
    >
      {/* 1. TOTAL AUDIENCE */}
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
            12,450
          </span>
        </div>
        <div className="mt-3 flex items-center gap-1.5 text-xs">
          <span className="inline-flex items-center gap-1 font-medium text-emerald-700 bg-emerald-50 border border-emerald-200/80 px-2 py-0.5 rounded-full text-[11px]">
            <TrendingUpIcon size={12} strokeWidth={2.5} />
            +8.4%
          </span>
          <span className="text-[#5B607A] text-[11px]">vs last mo</span>
        </div>
      </div>

      {/* 2. ACTIVE CAMPAIGNS */}
      <div className="bg-white border border-[#E3E1F1] rounded-2xl p-5 shadow-xs hover:border-[#6D4FD3]/30 hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 group">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
            Active Campaigns
          </span>
          <div className="h-9 w-9 rounded-xl bg-[#E0F7FA] text-[#0284C7] flex items-center justify-center group-hover:scale-110 transition-transform duration-200">
            <CampaignsIcon size={18} strokeWidth={2.2} />
          </div>
        </div>
        <div className="mt-3">
          <span className="text-3xl font-bold tracking-tight text-[#0F1222]">
            08
          </span>
        </div>
        <div className="mt-3 flex items-center">
          <span className="inline-flex items-center font-medium text-sky-700 bg-sky-50 border border-sky-200/80 px-2.5 py-0.5 rounded-full text-[11px]">
            3 in review
          </span>
        </div>
      </div>

      {/* 3. SAVED SEGMENTS */}
      <div className="bg-white border border-[#E3E1F1] rounded-2xl p-5 shadow-xs hover:border-[#6D4FD3]/30 hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 group">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
            Saved Segments
          </span>
          <div className="h-9 w-9 rounded-xl bg-[#E0F2F1] text-[#0D9488] flex items-center justify-center group-hover:scale-110 transition-transform duration-200">
            <SegmentsIcon size={18} strokeWidth={2.2} />
          </div>
        </div>
        <div className="mt-3">
          <span className="text-3xl font-bold tracking-tight text-[#0F1222]">
            24
          </span>
        </div>
        <div className="mt-3 flex items-center">
          <span className="text-[#5B607A] text-xs font-medium truncate">
            Rural & Urban cohorts
          </span>
        </div>
      </div>

      {/* 4. MESSAGE TEMPLATES */}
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
            36
          </span>
        </div>
        <div className="mt-3 flex items-center">
          <span className="inline-flex items-center font-medium text-[#6D4FD3] bg-[#F5F3FF] border border-[#E9E2FB] px-2.5 py-0.5 rounded-full text-[11px]">
            14 Multilingual
          </span>
        </div>
      </div>

      {/* 5. PENDING APPROVALS */}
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
            05
          </span>
        </div>
        <div className="mt-3 flex items-center">
          <span className="inline-flex items-center gap-1.5 font-medium text-rose-700 bg-rose-50 border border-rose-200/80 px-2.5 py-0.5 rounded-full text-[11px]">
            <span className="h-1.5 w-1.5 rounded-full bg-rose-500 shrink-0" />
            Action needed
          </span>
        </div>
      </div>
    </div>
  );
};
