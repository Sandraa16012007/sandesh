"use client";

import React from "react";
import { UserCheckIcon, UserMinusIcon, UserXIcon, UsersIcon, type IconProps } from "@/components/icons";
import type { AudienceStats } from "@/types/audience";

const CARDS: Array<{
  key: keyof Pick<AudienceStats, "total" | "active" | "inactive" | "opted_out">;
  label: string;
  accent: string;
  valueClass: string;
  icon: React.FC<IconProps>;
}> = [
  {
    key: "total",
    label: "Total Audience",
    accent: "bg-[#F4F0FD] text-[#6D4FD3]",
    valueClass: "text-[#0F1222]",
    icon: UsersIcon,
  },
  {
    key: "active",
    label: "Active",
    accent: "bg-emerald-50 text-emerald-600",
    valueClass: "text-emerald-700",
    icon: UserCheckIcon,
  },
  {
    key: "inactive",
    label: "Inactive",
    accent: "bg-slate-100 text-slate-500",
    valueClass: "text-slate-700",
    icon: UserMinusIcon,
  },
  {
    key: "opted_out",
    label: "Opted Out",
    accent: "bg-rose-50 text-rose-600",
    valueClass: "text-rose-700",
    icon: UserXIcon,
  },
];

export function AudienceStatsCards({
  stats,
  isLoading,
}: {
  stats: AudienceStats | null;
  isLoading: boolean;
}) {
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {CARDS.map((card) => (
        <div
          key={card.key}
          className="rounded-2xl border border-[#E3E1F1] bg-white p-4 shadow-xs sm:p-5"
        >
          <div className="flex items-center gap-2">
            <span
              className={`flex h-8 w-8 items-center justify-center rounded-lg ${card.accent}`}
              aria-hidden="true"
            >
              <card.icon size={16} strokeWidth={2.2} />
            </span>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] sm:text-xs">
              {card.label}
            </p>
          </div>
          {isLoading && !stats ? (
            <div className="mt-3 h-7 w-16 animate-pulse rounded-md bg-[#F0EEF8]" />
          ) : (
            <p className={`mt-2.5 text-2xl font-bold tracking-tight sm:text-3xl ${card.valueClass}`}>
              {(stats?.[card.key] ?? 0).toLocaleString("en-IN")}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}
