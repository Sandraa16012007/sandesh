"use client";

import React, { useState } from "react";
import Link from "next/link";
import { mockPendingApprovals } from "@/lib/mock-data";
import { CheckIcon, CloseIcon } from "@/components/icons";

export interface PendingApprovalsCardProps {
  className?: string;
}

const avatarThemes = [
  { bg: "bg-[#F5F3FF]", text: "text-[#6D4FD3]" },
  { bg: "bg-[#E0F2FE]", text: "text-[#0284C7]" },
  { bg: "bg-[#CCFBF1]", text: "text-[#0F766E]" },
];

export const PendingApprovalsCard: React.FC<PendingApprovalsCardProps> = ({
  className = "",
}) => {
  const [approvals, setApprovals] = useState(
    mockPendingApprovals.map((item) => ({
      ...item,
      status: "pending" as "pending" | "approved" | "rejected",
    }))
  );

  const handleAction = (id: string, action: "approved" | "rejected") => {
    setApprovals((prev) =>
      prev.map((item) => (item.id === id ? { ...item, status: action } : item))
    );
  };

  const pendingCount = approvals.filter((a) => a.status === "pending").length + 2; // total 5 as in design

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
              {pendingCount}
            </span>
          </div>
          <Link
            href="/approvals"
            className="text-xs font-semibold text-[#6D4FD3] hover:text-[#5B3FBD] transition-colors"
          >
            Review all
          </Link>
        </div>
        <p className="text-xs text-[#5B607A] mt-1">
          Department officials awaiting administrative nod for regional dispatch
        </p>
      </div>

      {/* List */}
      <div className="p-6 divide-y divide-[#E3E1F1]/50 space-y-4">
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

              {/* Right: Actions or Status feedback */}
              <div className="shrink-0 flex items-center gap-1.5">
                {person.status === "pending" ? (
                  <>
                    <button
                      type="button"
                      onClick={() => handleAction(person.id, "rejected")}
                      aria-label={`Reject ${person.name}`}
                      title="Reject"
                      className="h-8 w-8 rounded-lg bg-rose-50 text-rose-600 hover:bg-rose-100 hover:scale-105 active:scale-95 border border-rose-200/70 flex items-center justify-center transition-all duration-150"
                    >
                      <CloseIcon size={15} strokeWidth={2.5} />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleAction(person.id, "approved")}
                      aria-label={`Approve ${person.name}`}
                      title="Approve"
                      className="h-8 w-8 rounded-lg bg-teal-50 text-teal-700 hover:bg-teal-100 hover:scale-105 active:scale-95 border border-teal-200/70 flex items-center justify-center transition-all duration-150"
                    >
                      <CheckIcon size={15} strokeWidth={2.5} />
                    </button>
                  </>
                ) : person.status === "approved" ? (
                  <span className="inline-flex items-center gap-1 font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full text-[11px]">
                    <CheckIcon size={12} strokeWidth={2.5} />
                    Approved
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 font-medium text-rose-700 bg-rose-50 border border-rose-200 px-2 py-0.5 rounded-full text-[11px]">
                    <CloseIcon size={12} strokeWidth={2.5} />
                    Rejected
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
