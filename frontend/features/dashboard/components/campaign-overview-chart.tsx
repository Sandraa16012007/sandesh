"use client";

import type { DashboardSummaryResponse } from "@/types/dashboard";

const statuses = [
  ["APPROVED", "Approved", "#6D4FD3"],
  ["PENDING_APPROVAL", "In review", "#70D8FB"],
  ["DRAFT", "Draft", "#C4B5FD"],
  ["CANCELLED", "Cancelled", "#A0A4BA"],
] as const;
const legacyStatuses = [
  ["SCHEDULED", "Scheduled", "#38BDF8"],
  ["ACTIVE", "Active", "#2DD4BF"],
  ["COMPLETED", "Completed", "#A78BFA"],
] as const;

export function CampaignOverviewChart({ campaigns }: { campaigns: DashboardSummaryResponse["campaigns"] }) {
  const visibleStatuses = [...statuses, ...legacyStatuses.filter(([status]) => campaigns.by_status[status])];
  const maximum = Math.max(1, ...visibleStatuses.map(([status]) => campaigns.by_status[status] ?? 0));

  return (
    <section aria-labelledby="campaign-overview-title" className="rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
      <h3 id="campaign-overview-title" className="text-base font-semibold text-[#0F1222]">Campaign Overview</h3>
      <p className="mt-1 text-xs text-[#5B607A]">{campaigns.total.toLocaleString()} total campaigns</p>
      <dl className="mt-5 flex flex-wrap gap-2 text-center">
        {visibleStatuses.map(([status, label, color]) => {
          const count = campaigns.by_status[status] ?? 0;
          return <div key={status} className="flex min-w-12 flex-1 flex-col-reverse items-center gap-2">
            <dt className="text-xs font-medium text-[#5B607A]">{label}</dt>
            <dd className="flex flex-col items-center gap-2 text-sm font-semibold text-[#0F1222]">
              {count.toLocaleString()}
              <div aria-hidden="true" className="flex h-28 w-8 items-end sm:w-11">
                <div className="w-full rounded-t-md" style={{ height: `${count / maximum * 100}%`, backgroundColor: color }} />
              </div>
            </dd>
          </div>;
        })}
      </dl>
    </section>
  );
}
