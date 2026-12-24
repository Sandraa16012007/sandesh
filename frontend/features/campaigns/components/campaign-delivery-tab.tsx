"use client";

import React, { useCallback, useState } from "react";
import { cancelSchedule, getDeliveryContent, getMockEngagementLink, getRun, listDeliveries, listRuns, retryDelivery } from "@/api/distribution";
import { Can } from "@/components/auth";
import { Button } from "@/components/ui/button";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { Modal } from "@/features/users/components/modal";
import { DELIVERY_STATUSES, DISTRIBUTION_CHANNELS, type DeliveryFilters, type DeliveryStatus, type DistributionChannel } from "@/types/distribution";
import { usePermission } from "@/hooks";
import { useAppSelector } from "@/lib/store";
import { useDistributionResource } from "../hooks/useDistributionResource";
import {
  CHANNEL_LABEL, SIMULATION_LABEL, DistributionPanel, StatusBadge, controlClass, formatInstant, labelClass, languageName, reasonName, stateName,
} from "./distribution-display";

type DeliveryAction = { kind: "cancel"; scheduleId: number } | { kind: "retry"; messageId: number; runId: number };
const POLL_MS = 3_000;

export function CampaignDeliveryTab({ campaignId, selectedRun, onSelectRun, languages }: {
  campaignId: number; selectedRun: number | null; onSelectRun: (id: number) => void; languages: readonly string[];
}) {
  const [runsPage, setRunsPage] = useState(1);
  const loadRuns = useCallback((signal: AbortSignal) => listRuns(campaignId, runsPage, signal), [campaignId, runsPage]);
  const runs = useDistributionResource(`${campaignId}:runs:${runsPage}`, loadRuns, POLL_MS);
  const runId = selectedRun ?? runs.data?.results[0]?.id ?? null;

  return <div className="space-y-5">
    <DistributionPanel title="Campaign runs">
      {runs.error && <InlineAlert tone="error" title="Could not load runs">{runs.error.message}</InlineAlert>}
      {runs.loading && <p role="status" className="text-sm text-[#5B607A]">Loading campaign runs…</p>}
      {runs.data?.count === 0 && <p className="text-sm text-[#5B607A]">No campaign runs yet. Send or schedule from Distribution.</p>}
      {(runId !== null || !!runs.data?.count) && <div className="flex flex-wrap items-end gap-3">
        <label className={`${labelClass} min-w-52 grow`}><span>Campaign run</span>
          <select className={controlClass} value={runId ?? ""} onChange={event => onSelectRun(Number(event.target.value))}>
            {runId !== null && !runs.data?.results.some(run => run.id === runId) && <option value={runId}>Run #{runId}</option>}
            {runs.data?.results.map(run => <option key={run.id} value={run.id}>#{run.id} · {formatInstant(run.scheduled_at)} IST · {stateName(run.status)}</option>)}
          </select>
        </label>
        {(runs.data?.previous || runs.data?.next) && <div className="flex gap-2">
          <Button type="button" size="sm" variant="outline" disabled={!runs.data?.previous} onClick={() => setRunsPage(p => p - 1)}>Previous runs</Button>
          <Button type="button" size="sm" variant="outline" disabled={!runs.data?.next} onClick={() => setRunsPage(p => p + 1)}>More runs</Button>
        </div>}
      </div>}
    </DistributionPanel>
    {runId !== null && <RunDelivery key={runId} campaignId={campaignId} runId={runId} languages={languages} refreshRuns={runs.refresh} />}
  </div>;
}

function RunDelivery({ campaignId, runId, languages, refreshRuns }: {
  campaignId: number; runId: number; languages: readonly string[]; refreshRuns: () => void;
}) {
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<DeliveryFilters>({});
  const [action, setAction] = useState<DeliveryAction | null>(null);
  const [notice, setNotice] = useState("");
  const [reason, setReason] = useState("");
  const [viewMessage, setViewMessage] = useState<number | null>(null);
  const loadRun = useCallback((signal: AbortSignal) => getRun(campaignId, runId, signal), [campaignId, runId]);
  const loadRows = useCallback((signal: AbortSignal) => listDeliveries(campaignId, runId, page, filters, signal), [campaignId, runId, page, filters]);
  const run = useDistributionResource(`${campaignId}:run:${runId}`, loadRun, POLL_MS);
  const rows = useDistributionResource(`${campaignId}:delivery:${runId}:${page}:${JSON.stringify(filters)}`, loadRows, POLL_MS);
  const current = run.data;
  const totals = current?.delivery_totals ?? {};
  const statuses = DELIVERY_STATUSES.filter(status => (totals[status] ?? 0) > 0 || ["ACCEPTED", "DELIVERED", "SIMULATED", "UNKNOWN"].includes(status));

  const canManageAll = usePermission("campaigns.manage");
  const userRole = useAppSelector((state) => state.auth.user?.role);
  const isCommTeam = userRole === "COMMUNICATION_TEAM";
  const canCancelSchedule =
    Boolean(current?.schedule_cancellable) &&
    (canManageAll || (isCommTeam && Boolean(current?.channels.every((c) => c === "EMAIL" || c === "SMS"))));

  function updateFilter<K extends keyof DeliveryFilters>(key: K, value: DeliveryFilters[K]) {
    setPage(1);
    setFilters(previous => ({ ...previous, [key]: value || undefined }));
  }

  function refresh() {
    run.refresh();
    rows.refresh();
    refreshRuns();
  }

  return <>
    <DistributionPanel title={`Run #${runId}`} action={<div className="flex flex-wrap gap-2">
      <Button type="button" variant="outline" size="sm" onClick={refresh}>Refresh delivery</Button>
      {canCancelSchedule && current && <Button type="button" size="sm" variant="danger"
        onClick={() => setAction({ kind: "cancel", scheduleId: current.schedule_id })}>Cancel schedule</Button>}
    </div>}>
      {notice && <InlineAlert tone="success" onDismiss={() => setNotice("")}>{notice}</InlineAlert>}
      {run.error && <InlineAlert tone="error" title="Could not load run details">{run.error.message}</InlineAlert>}
      {run.loading && <p role="status" className="text-sm text-[#5B607A]">Loading run…</p>}
      {current && <>
        <div className="flex flex-wrap items-center gap-3" aria-label="Run status">
          <StatusBadge status={current.status} />
          {current.status === "COMPLETED" && !Object.entries(totals).some(([status, count]) => status !== "SKIPPED" && count > 0) && <strong className="text-sm">Completed · 0 messages sent</strong>}
          <span className="text-xs text-[#5B607A]">Scheduled {formatInstant(current.scheduled_at)} IST</span>
          {current.membership_count !== null && <span className="text-xs text-[#5B607A]">{current.membership_count} resolved recipients</span>}
          {current.reason_code && <span className="text-xs text-[#5B607A]">{reasonName(current.reason_code)}</span>}
        </div>
        <dl aria-label="Delivery totals" className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {statuses.map(status => <div key={status} className="rounded-lg border border-[#E3E1F1] p-3">
            <dt><StatusBadge status={status} /></dt>
            <dd className="mt-1 text-xl font-bold text-[#0F1222]">{totals[status] ?? 0}</dd>
          </div>)}
        </dl>
        {(totals.UNKNOWN ?? 0) > 0 && <InlineAlert tone="info">The provider outcome is unresolved. The worker checks for receipt evidence before the status can change.</InlineAlert>}
      </>}
    </DistributionPanel>

    <DistributionPanel title="Delivery records">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <label className={labelClass}><span>Filter channel</span><select className={controlClass} value={filters.channel ?? ""}
          onChange={event => updateFilter("channel", event.target.value as DistributionChannel)}>
          <option value="">All channels</option>{DISTRIBUTION_CHANNELS.map(channel => <option key={channel} value={channel}>{CHANNEL_LABEL[channel]}</option>)}
        </select></label>
        <label className={labelClass}><span>Filter status</span><select className={controlClass} value={filters.status ?? ""}
          onChange={event => updateFilter("status", event.target.value as DeliveryStatus)}>
          <option value="">All statuses</option>{DELIVERY_STATUSES.map(status => <option key={status} value={status}>{stateName(status)}</option>)}
        </select></label>
        <label className={labelClass}><span>Filter selected language</span><select className={controlClass} value={filters.selected_language ?? ""}
          onChange={event => updateFilter("selected_language", event.target.value)}>
          <option value="">All languages</option>{languages.map(code => <option key={code} value={code}>{languageName(code)}</option>)}
        </select></label>
        <form className="flex items-end gap-1.5" onSubmit={event => { event.preventDefault(); updateFilter("reason_code", reason.trim().toUpperCase()); }}>
          <label className={`${labelClass} min-w-0 grow`}><span>Reason code</span><input className={controlClass} value={reason} placeholder="e.g. MISSING_CONTACT" maxLength={64} onChange={event => setReason(event.target.value)} /></label>
          <Button variant="outline" size="sm" className="min-h-9" type="submit">Apply</Button>
        </form>
      </div>
      {filters.reason_code && <Button type="button" variant="ghost" size="sm" onClick={() => { setReason(""); updateFilter("reason_code", undefined); }}>Clear reason filter</Button>}
      {rows.error && <InlineAlert tone="error" title="Could not load delivery records">{rows.error.message}</InlineAlert>}
      {rows.loading && <p role="status" className="text-sm text-[#5B607A]">Loading delivery records…</p>}
      {rows.data?.count === 0 && <p className="text-sm text-[#5B607A]">{current?.status === "SCHEDULED" ? "Delivery rows will appear when the worker resolves membership." : "No delivery records match these filters."}</p>}
      {!!rows.data?.results.length && <div className="overflow-x-auto rounded-lg border border-[#E3E1F1]">
        <table className="w-full min-w-[760px] text-left text-sm" aria-label="Campaign deliveries">
          <thead className="bg-[#F4F3FB] text-xs text-[#5B607A]"><tr>{["Delivery", "Channel", "Outcome", "Selected language", "Timestamps (IST)", "Reason / action"].map(label => <th className="px-3 py-2.5" key={label} scope="col">{label}</th>)}</tr></thead>
          <tbody className="divide-y divide-[#E3E1F1]">{rows.data.results.map(row => <tr key={row.id} className="align-top">
            <td className="px-3 py-3"><span className="font-semibold">#{row.id}</span><p className="text-xs text-[#5B607A]">Contact hidden</p></td>
            <td className="px-3 py-3">{CHANNEL_LABEL[row.channel]}{SIMULATION_LABEL[row.channel] && <p className="text-xs text-[#5B607A]">{SIMULATION_LABEL[row.channel]}</p>}{row.sms_segments !== null && <p className="text-xs text-[#5B607A]">{row.sms_segments} {row.sms_segments === 1 ? "segment" : "segments"} · {row.sms_encoding}</p>}</td>
            <td className="px-3 py-3"><StatusBadge status={row.status} /><p className="mt-1 text-xs text-[#5B607A]">{row.attempt_count} {row.attempt_count === 1 ? "attempt" : "attempts"}</p></td>
            <td className="px-3 py-3">{row.selected_language ? languageName(row.selected_language) : "—"}
              {row.selection === "DEFAULT" && <p className="text-xs text-[#5B607A]">{row.selected_language === "en" ? "English fallback" : "Default"} for {languageName(row.preferred_language)}</p>}</td>
            <td className="px-3 py-3 text-xs text-[#5B607A]">
              {row.accepted_at && <p>Accepted {formatInstant(row.accepted_at)}</p>}
              {row.delivered_at && <p>Delivered {formatInstant(row.delivered_at)}</p>}
              {!row.accepted_at && !row.delivered_at && <p>Updated {formatInstant(row.updated_at)}</p>}
              {row.next_attempt_at && row.status === "RETRYING" && <p>Next attempt {formatInstant(row.next_attempt_at)}</p>}
            </td>
            <td className="px-3 py-3"><span title={row.reason_code}>{row.reason_code ? reasonName(row.reason_code) : "—"}</span>
              {!!row.missing_placeholders?.length && <p className="text-xs text-[#5B607A]">{row.missing_placeholders.join(", ")}</p>}
              <Can permission="campaigns.manage"><Button type="button" size="sm" variant="ghost" className="mt-1" onClick={() => setViewMessage(row.id)}>View message</Button></Can>
              {row.retry_available && (canManageAll || (isCommTeam && (row.channel === "EMAIL" || row.channel === "SMS"))) && (
                <Button type="button" size="sm" variant="outline" className="mt-1"
                  onClick={() => setAction({ kind: "retry", messageId: row.id, runId })}>Retry delivery</Button>
              )}</td>
          </tr>)}</tbody>
        </table>
      </div>}
      {rows.data && rows.data.count > 0 && <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#5B607A]">
        <p>{rows.data.count} {rows.data.count === 1 ? "record" : "records"} · Page {page}</p>
        <div className="flex gap-2"><Button type="button" variant="outline" size="sm" disabled={!rows.data.previous} onClick={() => setPage(p => p - 1)}>Previous page</Button>
          <Button type="button" variant="outline" size="sm" disabled={!rows.data.next} onClick={() => setPage(p => p + 1)}>Next page</Button></div>
      </div>}
    </DistributionPanel>
    {viewMessage !== null && <Can permission="campaigns.manage"><MessageContent campaignId={campaignId} runId={runId} messageId={viewMessage} onClose={() => setViewMessage(null)} /></Can>}
    {action && <ConfirmActionDialog title={action.kind === "cancel" ? "Cancel this schedule?" : "Retry this delivery?"}
      description={action.kind === "cancel" ? "Stop pending work and future occurrences in this schedule. Provider submissions already made retain their outcomes." : "Queue another attempt. The worker checks current consent and contact details before handing it to the provider."}
      cancelLabel={action.kind === "cancel" ? "Keep schedule" : "Close"}
      confirmLabel={action.kind === "cancel" ? "Cancel schedule" : "Queue retry"} variant={action.kind === "cancel" ? "danger" : "primary"}
      onClose={() => setAction(null)} onConfirm={async () => {
        if (action.kind === "cancel") await cancelSchedule(campaignId, action.scheduleId);
        else await retryDelivery(campaignId, action.runId, action.messageId);
      }} onSuccess={() => {
        setNotice(action.kind === "cancel" ? "Schedule cancelled." : "Retry queued.");
        setAction(null);
        refresh();
      }} />}
  </>;
}

function MessageContent({ campaignId, runId, messageId, onClose }: { campaignId: number; runId: number; messageId: number; onClose: () => void }) {
  const load = useCallback((signal: AbortSignal) => getDeliveryContent(campaignId, runId, messageId, signal), [campaignId, runId, messageId]);
  const { data, loading, error, refresh } = useDistributionResource(`${campaignId}:${runId}:${messageId}`, load);
  const [fixture, setFixture] = useState<{ url?: string; error?: boolean; loading?: boolean }>({});

  async function loadFixture() {
    setFixture({ loading: true });
    try {
      const { url } = await getMockEngagementLink(campaignId, runId, messageId);
      setFixture({ url });
    } catch {
      setFixture({ error: true });
    }
  }

  return <Modal open size="lg" title="View message" onClose={onClose}>
    {loading && <p role="status">Loading saved message…</p>}
    {error && <InlineAlert tone="error">
      <p>{error.message}</p>
      <Button className="mt-2" size="sm" variant="outline" type="button" onClick={refresh}>Retry loading message</Button>
    </InlineAlert>}
    {data && <div className="space-y-4 text-sm">
      <div className="flex flex-wrap items-center gap-2"><strong>{SIMULATION_LABEL[data.channel] ?? CHANNEL_LABEL[data.channel]}</strong><StatusBadge status={data.outcome} />
        {data.payload?.language && <span>{languageName(data.payload.language)}</span>}{data.attempt_number && <span>Attempt {data.attempt_number}</span>}</div>
      {data.payload ? <>
        {data.payload.masked_destination && <p>Destination {data.payload.masked_destination}</p>}
        {data.payload.subject && <p className="font-semibold whitespace-pre-wrap">{data.payload.subject}</p>}
        <p className="whitespace-pre-wrap break-words rounded-lg border border-[#E3E1F1] bg-[#F9F8FD] p-4">{data.payload.body}</p>
      </> : <p>Message content is unavailable for this attempt.</p>}
      {data.mock_engagement_available && <div className="space-y-2">
        {fixture.error && <InlineAlert tone="error">The local SMS link is unavailable.</InlineAlert>}
        {fixture.url ? <a className="inline-flex min-h-10 items-center font-semibold text-[#5B3FBD] underline"
          href={fixture.url} target="_blank" rel="noreferrer">Open SMS link</a>
          : <Button type="button" variant="outline" isLoading={fixture.loading} onClick={() => void loadFixture()}>Reveal local SMS link</Button>}
      </div>}
    </div>}
  </Modal>;
}
