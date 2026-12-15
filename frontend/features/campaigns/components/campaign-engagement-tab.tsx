"use client";

import { useCallback, useState } from "react";
import { getEngagement, listRuns } from "@/api/distribution";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/features/users/components/inline-alert";
import type { DeliveryStatus, DistributionChannel, EngagementMetric, EngagementSummary } from "@/types/distribution";
import { useDistributionResource } from "../hooks/useDistributionResource";
import { CHANNEL_LABEL, SIMULATION_LABEL, DistributionPanel, controlClass, formatInstant, labelClass, languageName, stateName } from "./distribution-display";

const measures = [
  ["visit", "Tracked visits"], ["feedback", "Feedback responses"], ["participate", "Participation"],
  ["provider_open", "Provider opens"], ["proxy_open", "Proxy opens"], ["unsubscribe", "Unsubscribes"],
] as const;
const deliveryStatuses = ["DELIVERED", "ACCEPTED", "SIMULATED", "UNKNOWN", "SKIPPED", "FAILED"] as const;
const sentimentStates = [["pending", "Pending"], ["classified", "Classified"], ["unclassified", "Unclassified"], ["failed", "Failed"]] as const;
const sentimentLabels = [["positive", "Positive"], ["neutral", "Neutral"], ["negative", "Negative"], ["mixed", "Mixed"]] as const;
const isOpenMetric = (key: EngagementMetric) => key === "provider_open" || key === "proxy_open";

function Value({ value }: { value: number | null }) {
  return value === null ? <span className="text-xs font-medium text-[#5B607A]">Unavailable</span> : <>{value.toLocaleString("en-IN")}</>;
}

export function CampaignEngagementTab({ campaignId, runId, onSelectRun }: {
  campaignId: number; runId: number | null; onSelectRun: (id: number | null) => void;
}) {
  const [page, setPage] = useState(1);
  const loadRuns = useCallback((signal: AbortSignal) => listRuns(campaignId, page, signal), [campaignId, page]);
  const loadSummary = useCallback((signal: AbortSignal) => getEngagement(campaignId, runId, signal), [campaignId, runId]);
  const runs = useDistributionResource(`${campaignId}:engagement-runs:${page}`, loadRuns);
  const report = useDistributionResource(`${campaignId}:engagement:${runId ?? "all"}`, loadSummary);
  const summary = report.data;
  return <div className="space-y-5">
    <DistributionPanel title="Engagement" action={<Button type="button" size="sm" variant="outline" onClick={() => {
      runs.refresh();
      report.refresh();
    }}>Refresh engagement</Button>}>
      {runs.error && <InlineAlert tone="error" title="Could not load campaign runs">{runs.error.message}</InlineAlert>}
      <div className="flex flex-wrap items-end gap-3">
        <label className={`${labelClass} w-full max-w-lg`}>
          <span>Engagement run</span>
          <select className={controlClass} value={runId ?? ""} onChange={event => onSelectRun(event.target.value ? Number(event.target.value) : null)}>
            <option value="">All campaign runs</option>
            {runId !== null && !runs.data?.results.some(item => item.id === runId) && <option value={runId}>Run #{runId}</option>}
            {runs.data?.results.map(item => <option key={item.id} value={item.id}>
              #{item.id} · {formatInstant(item.scheduled_at)} IST · {stateName(item.status)}
            </option>)}
          </select>
        </label>
        {(runs.data?.previous || runs.data?.next) && <div className="flex gap-2">
          <Button type="button" size="sm" variant="outline" disabled={!runs.data?.previous} onClick={() => setPage(value => value - 1)}>Previous runs</Button>
          <Button type="button" size="sm" variant="outline" disabled={!runs.data?.next} onClick={() => setPage(value => value + 1)}>More runs</Button>
        </div>}
      </div>
      {report.error && <InlineAlert tone="error" title="Could not load engagement">{report.error.message}</InlineAlert>}
      {report.loading && <p role="status" className="text-sm">Loading engagement…</p>}
      {summary && <>
        <dl aria-label="Engagement totals" className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
          {measures.map(([key, label]) => <div key={key} className="rounded-lg border border-[#E3E1F1] p-3">
            <dt className="text-xs font-semibold text-[#5B607A]">{label}</dt>
            <dd className="mt-1 text-xl font-bold">
              <Value value={(isOpenMetric(key) ? summary.availability.provider_open_events
                : summary.availability.tracked_actions || summary.metrics[key] > 0) ? summary.metrics[key] : null} />
            </dd>
          </div>)}
        </dl>
        <p className="text-xs text-[#5B607A]">Clicks are unique tracked link visits. Mailpit and simulated channels do not report opens.</p>
        <p className="text-xs text-[#5B607A]">Updated {formatInstant(summary.as_of)} IST</p>
      </>}
    </DistributionPanel>
    {summary && <>
      <Breakdown summary={summary} />
      <Feedback summary={summary} />
    </>}
  </div>;
}

type Cohort = {
  channel: DistributionChannel;
  language: string;
  providers: string[];
  tracked: boolean;
  actions: Partial<Record<EngagementMetric, number>>;
  outcomes: Partial<Record<DeliveryStatus, number>>;
};

function Breakdown({ summary }: { summary: EngagementSummary }) {
  const groups = new Map<string, Cohort>();
  function cohort(channel: DistributionChannel, language: string) {
    const key = `${channel}:${language}`;
    if (!groups.has(key)) groups.set(key, { channel, language, providers: [], tracked: false, actions: {}, outcomes: {} });
    return groups.get(key)!;
  }
  for (const row of summary.coverage) Object.assign(cohort(row.channel, row.language), { providers: row.providers, tracked: row.tracked_actions });
  for (const row of summary.delivery) cohort(row.channel, row.selected_language).outcomes[row.status] = row.count;
  for (const row of summary.by_language) cohort(row.channel, row.language).actions[row.kind] = row.count;
  return <DistributionPanel title="Channel and sent language">
    {!groups.size ? <p className="text-sm text-[#5B607A]">Delivery and engagement results will appear after a run starts.</p> : (
      <div className="grid gap-3 lg:grid-cols-2">
        {[...groups.values()].map(group => {
          const hasOpenEvidence = !!(group.actions.provider_open || group.actions.proxy_open);
          return <section key={`${group.channel}:${group.language}`} aria-label={`${CHANNEL_LABEL[group.channel]} · ${group.language ? languageName(group.language) : "No sent language"}`}
            className="space-y-3 rounded-lg border border-[#E3E1F1] p-4">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold">{CHANNEL_LABEL[group.channel]} · {group.language ? languageName(group.language) : "No sent language"}</h3>
              {group.providers.map(provider => <Badge key={provider} size="sm" showDot={false}
                variant={provider === "brevo" ? "warning" : provider === "mailpit" ? "teal" : "purple"}>
                {provider === "mock" ? `${SIMULATION_LABEL[group.channel]} · simulated` : provider === "mailpit" ? "Mailpit · local"
                  : provider === "brevo_fixture" ? "Brevo · fixture" : provider === "brevo" ? "Brevo · live" : provider}
              </Badge>)}
            </div>
            <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {measures.map(([key, label]) => <div key={key}>
                <dt className="text-xs text-[#5B607A]">{label}</dt>
                <dd className="text-sm font-semibold"><Value value={(isOpenMetric(key) ? hasOpenEvidence : group.tracked || !!group.actions[key])
                  ? (group.actions[key] ?? 0) : null} /></dd>
              </div>)}
            </dl>
            <div className="flex flex-wrap gap-2">
              {deliveryStatuses.filter(status => group.outcomes[status]).map(status => <Badge size="sm" showDot={false} key={status}>
                {stateName(status)} {group.outcomes[status]}
              </Badge>)}
            </div>
          </section>;
        })}
      </div>
    )}
  </DistributionPanel>;
}

function Feedback({ summary }: { summary: EngagementSummary }) {
  return <DistributionPanel title="Feedback and sentiment">
    {!summary.metrics.feedback ? <p className="text-sm text-[#5B607A]">
      {summary.availability.tracked_actions ? "No feedback responses yet." : "Feedback measurement is unavailable for this selection."}
    </p> : <div className="grid gap-4 md:grid-cols-3">
      <Counts title="Ratings" entries={[5, 4, 3, 2, 1].map(rating => [`${rating} out of 5`, summary.ratings[rating] ?? 0])} />
      <Counts title="Sentiment processing" entries={sentimentStates.map(([key, label]) => [label, summary.sentiment[key] ?? 0])} />
      <Counts title="Classified sentiment" entries={sentimentLabels.map(([key, label]) => [label, summary.sentiment_labels[key] ?? 0])} />
    </div>}
  </DistributionPanel>;
}

function Counts({ title, entries }: { title: string; entries: [string, number][] }) {
  return <section aria-label={title} className="rounded-lg border border-[#E3E1F1] p-3">
    <h3 className="mb-2 text-sm font-semibold">{title}</h3>
    <dl className="space-y-1 text-sm">
      {entries.map(([label, count]) => <div key={label} className="flex justify-between gap-2"><dt>{label}</dt><dd className="font-semibold">{count}</dd></div>)}
    </dl>
  </section>;
}
