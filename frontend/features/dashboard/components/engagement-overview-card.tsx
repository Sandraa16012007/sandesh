"use client";

import { fetchDashboardEngagementApi } from "@/api/dashboard";
import { useDistributionResource } from "@/features/campaigns/hooks/useDistributionResource";
import { InlineAlert } from "@/features/users/components/inline-alert";

export function EngagementOverviewCard() {
  const { data, error, loading } = useDistributionResource("dashboard-engagement", fetchDashboardEngagementApi);
  const metrics = data && [
    ["Confirmed recipients", data.confirmed_reach],
    ["Tracked visits", data.engagement.visit],
    ["Feedback responses", data.engagement.feedback],
    ["Confirmed participation", data.engagement.participate],
  ] as const;

  return (
    <section aria-labelledby="engagement-overview-title" className="rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
      <h3 id="engagement-overview-title" className="text-base font-semibold text-[#0F1222]">Campaign Engagement</h3>
      <p className="mt-1 text-xs text-[#5B607A]">Campaign runs scheduled in the last 30 calendar days (UTC)</p>
      {loading && <p role="status" className="mt-4 text-sm text-[#5B607A]">Loading engagement…</p>}
      {error && <InlineAlert tone="error" className="mt-4">Campaign engagement could not be loaded.</InlineAlert>}
      {metrics && <dl className="mt-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {metrics.map(([label, count]) => <div key={label}>
          <dt className="text-xs text-[#5B607A]">{label}</dt>
          <dd className="mt-1 text-xl font-semibold text-[#0F1222]">{count.toLocaleString()}</dd>
        </div>)}
      </dl>}
    </section>
  );
}
