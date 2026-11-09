"use client";

import React from "react";
import { mockCampaignOverview } from "@/lib/mock-data";

export interface CampaignOverviewChartProps {
  className?: string;
}

export const CampaignOverviewChart: React.FC<CampaignOverviewChartProps> = ({
  className = "",
}) => {
  const { approved, inReview, draft, totalPlanned, activeChannels, deliveryTarget } =
    mockCampaignOverview;

  const maxVal = Math.max(approved, inReview, draft, 16);
  const maxHeightPx = 110;

  const bars = [
    {
      label: "Approved",
      value: approved < 10 ? `0${approved}` : `${approved}`,
      heightPx: Math.round((approved / maxVal) * maxHeightPx),
      color: "#6D4FD3", // deep purple
    },
    {
      label: "Review",
      value: inReview < 10 ? `0${inReview}` : `${inReview}`,
      heightPx: Math.round((inReview / maxVal) * maxHeightPx),
      color: "#70D8FB", // cyan/mint
    },
    {
      label: "Draft",
      value: draft < 10 ? `0${draft}` : `${draft}`,
      heightPx: Math.round((draft / maxVal) * maxHeightPx),
      color: "#C4B5FD", // lavender
    },
  ];

  return (
    <div
      className={`bg-white border border-[#E3E1F1] rounded-2xl p-6 shadow-xs flex flex-col justify-between ${className}`}
    >
      {/* Header */}
      <div className="pb-2">
        <h3 className="text-base font-semibold text-[#0F1222] tracking-tight">
          Campaign Overview
        </h3>
        <p className="text-xs text-[#5B607A] mt-1">
          Pipeline validation and approval workflow status
        </p>
      </div>

      {/* 3 Vertical Bars */}
      <div className="flex items-end justify-center gap-8 sm:gap-12 pt-6 pb-4">
        {bars.map((bar) => (
          <div key={bar.label} className="flex flex-col items-center">
            {/* Value above bar */}
            <span className="text-sm font-bold text-[#0F1222] mb-2 tracking-tight">
              {bar.value}
            </span>

            {/* Vertical Bar */}
            <div className="h-[110px] flex items-end">
              <div
                className="w-11 sm:w-13 rounded-t-xl transition-all duration-150 ease-out hover:opacity-80 cursor-pointer"
                style={{
                  height: `${bar.heightPx}px`,
                  backgroundColor: bar.color,
                }}
              />
            </div>

            {/* Label below bar */}
            <span className="text-xs font-medium text-[#5B607A] mt-2.5">
              {bar.label}
            </span>
          </div>
        ))}
      </div>

      {/* Bottom Metrics Row */}
      <div className="mt-4 bg-[#F8F7FD] border border-[#E3E1F1]/80 rounded-xl p-3.5 grid grid-cols-3 divide-x divide-[#E3E1F1]/80 text-center">
        <div className="px-2">
          <p className="text-[10px] font-semibold text-[#5B607A] uppercase tracking-wider">
            Total Planned
          </p>
          <p className="text-sm sm:text-base font-bold text-[#0F1222] mt-0.5">
            {totalPlanned}
          </p>
        </div>

        <div className="px-2">
          <p className="text-[10px] font-semibold text-[#5B607A] uppercase tracking-wider">
            Active Channels
          </p>
          <p className="text-sm sm:text-base font-bold text-[#0F1222] mt-0.5">
            {activeChannels.join(" + ")}
          </p>
        </div>

        <div className="px-2">
          <p className="text-[10px] font-semibold text-[#5B607A] uppercase tracking-wider">
            Delivery Target
          </p>
          <p className="text-sm sm:text-base font-bold text-emerald-600 mt-0.5">
            {deliveryTarget}%
          </p>
        </div>
      </div>
    </div>
  );
};
