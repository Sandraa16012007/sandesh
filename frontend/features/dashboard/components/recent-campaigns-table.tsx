"use client";

import React from "react";
import Link from "next/link";
import type { RecentCampaign } from "@/types/dashboard";
import { Badge } from "@/components/ui/badge";
import { ChevronRightIcon, DownloadIcon } from "@/components/icons";

export interface RecentCampaignsTableProps {
  className?: string;
  campaigns?: RecentCampaign[];
}

const getBadgeVariant = (status: RecentCampaign["status"]) => {
  switch (status) {
    case "Approved":
      return "approved";
    case "Scheduled":
      return "pending";
    case "Active":
    case "Completed":
      return "teal";
    case "Cancelled":
      return "neutral";
    case "In Review":
      return "purple";
    case "Draft":
    default:
      return "draft";
  }
};

const getCategoryColor = (dept: string) => {
  switch (dept) {
    case "Public Health":
      return "bg-rose-50 text-rose-600 border-rose-200/60";
    case "Education":
      return "bg-sky-50 text-sky-600 border-sky-200/60";
    case "Jal Shakti":
      return "bg-teal-50 text-teal-600 border-teal-200/60";
    case "Child Welfare":
      return "bg-purple-50 text-purple-600 border-purple-200/60";
    default:
      return "bg-slate-50 text-slate-600 border-slate-200/60";
  }
};

export const RecentCampaignsTable: React.FC<RecentCampaignsTableProps> = ({
  className = "",
  campaigns = [],
}) => {
  return (
    <div
      className={`bg-white border border-[#E3E1F1] rounded-2xl shadow-xs overflow-hidden flex flex-col justify-between ${className}`}
    >
      {/* Header */}
      <div className="p-6 pb-4 border-b border-[#E3E1F1]/70 flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-[#0F1222] tracking-tight">
            Recent Campaigns
          </h3>
          <p className="text-xs text-[#5B607A] mt-1">
            Recently updated campaigns in this workspace.
          </p>
        </div>
        <Link
          href="/campaigns"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-all duration-150 hover:underline underline-offset-2 active:scale-95"
        >
          View all
          <ChevronRightIcon size={14} />
        </Link>
      </div>

      {campaigns.length === 0 ? (
        <div className="p-6 text-center text-xs text-[#5B607A]">
          No recent campaigns yet. Create your first campaign to see it here.
        </div>
      ) : (
        // Table Container
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-[#FAF9FD] border-b border-[#E3E1F1]/70">
                <th className="py-3 px-6 text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
                  Campaign Name
                </th>
                <th className="py-3 px-4 text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
                  Category
                </th>
                <th className="py-3 px-4 text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
                  Audience Segment
                </th>
                <th className="py-3 px-4 text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase">
                  Status
                </th>
                <th className="py-3 px-6 text-[11px] font-semibold tracking-wider text-[#5B607A] uppercase text-right">
                  Updated
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E3E1F1]/50 text-xs">
              {campaigns.map((camp) => (
                <tr
                  key={camp.id}
                  className="hover:bg-[#FAF9FD]/80 transition-colors group cursor-pointer"
                >
                  <td className="py-3.5 px-6">
                    <div className="flex items-center gap-2.5">
                      <span className="font-semibold text-[#0F1222] group-hover:text-[#6D4FD3] transition-colors line-clamp-1">
                        {camp.name}
                      </span>
                    </div>
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded-md font-medium text-[11px] border ${getCategoryColor(
                        camp.department
                      )}`}
                    >
                      {camp.department}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-[#5B607A] max-w-[200px] truncate">
                    {camp.targetAudience}
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <Badge variant={getBadgeVariant(camp.status)} size="sm">
                      {camp.status}
                    </Badge>
                  </td>
                  <td className="py-3.5 px-6 text-right text-[#5B607A] font-medium whitespace-nowrap">
                    {camp.updatedAt}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Footer */}
      <div className="p-4 px-6 border-t border-[#E3E1F1]/70 bg-[#FAF9FD]/50 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#5B607A]">
        <span>
          Showing {campaigns.length} campaign{campaigns.length !== 1 ? "s" : ""}
        </span>
        <button
          type="button"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#6D4FD3] hover:text-[#5B3FBD] hover:underline underline-offset-2 transition-all duration-150 active:scale-95"
        >
          <DownloadIcon size={14} />
          Download Registry Report (CSV)
        </button>
      </div>
    </div>
  );
};
