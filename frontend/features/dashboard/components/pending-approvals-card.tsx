"use client";

import React from "react";
import Link from "next/link";
import { CloseIcon, UsersIcon } from "@/components/icons";
import type { PendingApproval } from "@/types/dashboard";

const avatarThemes = [
  { bg: "bg-[#F5F3FF]", text: "text-[#6D4FD3]" },
  { bg: "bg-[#E0F2FE]", text: "text-[#0284C7]" },
  { bg: "bg-[#CCFBF1]", text: "text-[#0F766E]" },
];

export interface PendingApprovalsCardProps {
  className?: string;
  /** Administrator-only: registrations awaiting approval. Empty in Milestone 1
    until the first pending registration exists. */
  approvals?: PendingApproval[];
  total?: number;
}

export const PendingApprovalsCard: React.FC<PendingApprovalsCardProps> = ({
  className = "",
  approvals = [],
  total = approvals.length,
}) => {
  if (total === 0) {
    return (
      <div
        className={`bg-white border border-[#E3E1F1] rounded-2xl shadow-xs overflow-hidden flex flex-col justify-between ${className}`}
      >
        <div className="p-6 pb-4 border-b border-[#E3E1F1]/70">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <h3 className="text-base font-semibold text-[#0F1222] tracking-tight">
                Pending Approvals
              </h3>
              <span className="inline-flex items-center justify-center h-5 px-1.5 min-w-[20px] rounded-full bg-[#E3E1F1] text-[#5B607A] text-xs font-bold">
                0
              </span>
            </div>
            <Link
              href="/users?status=PENDING"
              className="text-xs font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
            >
              Review all
            </Link>
          </div>
          <p className="text-xs text-[#5B607A] mt-1">
            No registrations are awaiting administrator approval at the moment.
          </p>
        </div>
        <div className="p-6 text-center text-xs text-[#5B607A]">
          <UsersIcon size={14} className="mr-1.5 text-[#6D4FD3]" />
          Approve or reject registration requests from the User Management
          workspace.
        </div>
      </div>
    );
  }

  return (
    <div
      className={`bg-white border border-[#E3E1F1] rounded-2xl shadow-xs overflow-hidden flex flex-col justify-between ${className}`}
    >
      {/* Header */}
      <div className="p-6 pb-4 border-b border-[#E3E1F1]/70">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <h3 className="text-base font-semibold text-[#0F1222] tracking-tight">
              Pending Approvals
            </h3>
            <span className="inline-flex items-center justify-center h-5 px-1.5 min-w-[20px] rounded-full bg-rose-100 text-rose-700 text-xs font-bold">
              {total.toLocaleString()}
            </span>
          </div>
          <Link
            href="/users?status=PENDING"
            className="text-xs font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
          >
            Review all
          </Link>
        </div>
        <p className="text-xs text-[#5B607A] mt-1">
          Registrations awaiting administrator approval.
        </p>
      </div>

      {/* List */}
      <div className="p-6 space-y-4">
        {approvals.map((person, idx) => {
          const theme = avatarThemes[idx % avatarThemes.length];
          return (
            <div
              key={person.id}
              className={`flex items-center justify-between gap-3 ${
                idx > 0 ? "pt-4" : ""
              }`}
            >
              {/* Left: Avatar + Details */}
              <div className="flex items-center gap-3 min-w-0">
                <div
                  className={`h-10 w-10 rounded-full shrink-0 flex items-center justify-center font-bold text-xs ${theme.bg} ${theme.text}`}
                >
                  {person.initials}
                </div>
                <div className="min-w-0">
                  <h4 className="text-sm font-semibold text-[#0F1222] truncate">
                    {person.name}
                  </h4>
                  <p className="text-xs text-[#5B607A] truncate">
                    {person.department}
                  </p>
                  <p className="text-[11px] text-[#5B607A]/80 mt-0.5">
                    Applied: {person.appliedTime}
                  </p>
                </div>
              </div>

              {/* Right: Status feedback */}
              <div className="shrink-0 flex items-center gap-1.5">
                <span className="inline-flex items-center gap-1 font-medium text-rose-700 bg-rose-50 border border-rose-200 px-2 py-0.5 rounded-full text-[11px]">
                  <CloseIcon size={12} strokeWidth={2.5} />
                  Pending
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
