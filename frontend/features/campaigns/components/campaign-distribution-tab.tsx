"use client";

import React, { useCallback, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { estimateReach, getReadiness, submitSchedule, updateApprovedCopy } from "@/api/distribution";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import type { Campaign } from "@/types/campaigns";
import { DISTRIBUTION_CHANNELS, type Cadence, type DistributionChannel, type SchedulePayload } from "@/types/distribution";
import { usePermission } from "@/hooks";
import { useAppSelector } from "@/lib/store";
import { useDistributionResource } from "../hooks/useDistributionResource";
import { ApprovalCopy } from "./approval-copy";
import {
  CHANNEL_LABEL, DistributionPanel, ProviderBadge, ZONES, controlClass, formatInstant, labelClass, languageName,
  reasonName, scheduleInstant, type ScheduleZone,
} from "./distribution-display";

type Submission = { payload: SchedulePayload; description: string };
type RequestIdentity = { payload: string; key: string };

function requestIdentity(storageKey: string, payload: SchedulePayload, previous: RequestIdentity | null): RequestIdentity {
  const serialized = JSON.stringify(payload);
  if (previous?.payload === serialized) return previous;
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey) ?? "null") as RequestIdentity | null;
    if (saved?.payload === serialized && typeof saved.key === "string") return saved;
  } catch { /* Use in-memory state if browser storage is unavailable. */ }
  const identity = { payload: serialized, key: crypto.randomUUID() };
  try { sessionStorage.setItem(storageKey, JSON.stringify(identity)); } catch { /* In-memory fallback. */ }
  return identity;
}

export function CampaignDistributionTab({ campaign, onScheduled, onRefresh }: { campaign: Campaign; onScheduled: (runId: number) => void; onRefresh?: () => void }) {
  const canManageAll = usePermission("campaigns.manage");
  const userRole = useAppSelector((state) => state.auth.user?.role);
  const canDispatch = canManageAll || userRole === "COMMUNICATION_TEAM";
  const [selected, setSelected] = useState<DistributionChannel[]>(["EMAIL", "SMS"]);
  const [fallbackToEnglish, setFallbackToEnglish] = useState(false);
  const [timing, setTiming] = useState<"now" | "later">("now");
  const [startsAt, setStartsAt] = useState("");
  const [zone, setZone] = useState<ScheduleZone>("Asia/Kolkata");
  const [cadence, setCadence] = useState<Cadence>("ONCE");
  const [occurrences, setOccurrences] = useState("2");
  const [submission, setSubmission] = useState<Submission | null>(null);
  const [scheduleError, setScheduleError] = useState("");
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [editSubject, setEditSubject] = useState("");
  const [editBody, setEditBody] = useState("");
  const [savingCopy, setSavingCopy] = useState(false);
  const [copyError, setCopyError] = useState("");
  const [copyNotice, setCopyNotice] = useState("");
  const [copyOverrides, setCopyOverrides] = useState<Record<string, { subject: string; body: string }>>({});
  const pendingKey = useRef<RequestIdentity | null>(null);
  const startedRun = useRef<number | null>(null);
  const approved = campaign.approval_summary?.ready ?? (campaign.status === "APPROVED" && campaign.template_snapshot_status === "captured");
  const channels = useMemo(() => DISTRIBUTION_CHANNELS.filter(channel => selected.includes(channel)), [selected]);
  const loadReadiness = useCallback((signal: AbortSignal) => getReadiness(campaign.id, signal), [campaign.id]);
  const loadEstimate = useCallback(
    (signal: AbortSignal) => estimateReach(campaign.id, channels, signal, fallbackToEnglish),
    [campaign.id, channels, fallbackToEnglish],
  );
  const readiness = useDistributionResource(`readiness:${campaign.id}`, loadReadiness);
  const estimate = useDistributionResource(approved && channels.length ? `${campaign.id}:${channels.join()}:${fallbackToEnglish}` : null, loadEstimate);
  const missingLanguages = Object.entries(estimate.data?.missing_languages ?? {});
  const missingEnglish = estimate.data?.missing_english_channels ?? [];
  const providersReady = channels.every(channel => readiness.data?.[channel]?.ready) && !readiness.error;
  const storageKey = `sandesh-distribution:${campaign.id}:${campaign.approved_at}`;

  function reviewSchedule() {
    setScheduleError("");
    const payload: SchedulePayload = fallbackToEnglish ? { channels, fallback_to_english: true } : { channels };
    if (timing === "now") {
      setSubmission({ payload, description: `Queue ${channels.map(channel => CHANNEL_LABEL[channel]).join(" and ")} for the next worker tick.` });
      return;
    }
    const instant = scheduleInstant(startsAt, zone);
    if (!startsAt || !Number.isFinite(instant.getTime()) || instant.getTime() <= Date.now()) {
      setScheduleError("Choose a future date and time in the selected timezone.");
      return;
    }
    const count = cadence === "ONCE" ? 1 : Number(occurrences);
    if (!Number.isInteger(count) || (cadence !== "ONCE" && (count < 2 || count > 12))) {
      setScheduleError("Daily and weekly schedules require 2 to 12 occurrences.");
      return;
    }
    payload.scheduled_at = instant.toISOString();
    payload.cadence = cadence;
    payload.occurrence_count = count;
    setSubmission({ payload, description: `${channels.map(channel => CHANNEL_LABEL[channel]).join(" and ")} · ${formatInstant(payload.scheduled_at, zone)} (${ZONES[zone]}) · ${count} ${count === 1 ? "occurrence" : `${cadence.toLowerCase()} occurrences`}.` });
  }

  return <div className="space-y-5">
    {approved && <InlineAlert tone="success" title="Approved copy ready">Send now or schedule using the frozen campaign copy.</InlineAlert>}
    {!approved && campaign.status === "APPROVED" && <InlineAlert tone="error" title="Campaign needs a fresh approval">
      Revert to draft, fix the included copy or audience, then submit and approve the campaign again. Previous runs stay in Delivery.
    </InlineAlert>}
    {(!approved || !!campaign.approval_summary?.issues.length) && <ApprovalCopy campaign={campaign} showCopy={false} />}
    <DistributionPanel title="Channels">
      {readiness.error && <InlineAlert tone="error" title="Could not load provider readiness">{readiness.error.message}</InlineAlert>}
      <div className="grid gap-3 sm:grid-cols-2">
        {DISTRIBUTION_CHANNELS.map(channel => {
          const provider = readiness.data?.[channel];
          const channelRestricted = !canManageAll && channel !== "EMAIL" && channel !== "SMS";
          return <div key={channel} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E3E1F1] bg-[#F9F8FD] p-3">
            <label className={`inline-flex items-center gap-2 text-sm font-semibold ${channelRestricted ? "opacity-50 cursor-not-allowed" : ""}`}>
              <input type="checkbox" disabled={channelRestricted} checked={selected.includes(channel)} onChange={event => {
                const checked = event.target.checked;
                setFallbackToEnglish(false);
                setSelected(current => checked ? [...current, channel] : current.filter(item => item !== channel));
              }} className="size-4 accent-[#6D4FD3]" />
              {CHANNEL_LABEL[channel]}
            </label>
            <ProviderBadge readiness={provider} channel={channel} />
            {channelRestricted && <p className="w-full text-xs text-[#5B607A]">Manager or Admin only</p>}
            {provider?.reason_code && <p className="w-full text-xs text-[#5B607A]">{reasonName(provider.reason_code)}</p>}
          </div>;
        })}
      </div>
      {channels.includes("EMAIL") && readiness.data?.EMAIL.engagement_link_enabled === false &&
        <InlineAlert title="Email engagement links are off">
          Enable campaign engagement and configure the public frontend URL before sending to collect visits and feedback.
        </InlineAlert>}
    </DistributionPanel>

    <DistributionPanel title="Reach estimate" action={<Button type="button" size="sm" variant="outline"
      disabled={!approved || !channels.length || estimate.loading} onClick={estimate.refresh}>Refresh estimate</Button>}>
      {!approved ? <p className="text-sm text-[#5B607A]">Approve the campaign and capture its templates to estimate reach.</p>
        : channels.length === 0 ? <p className="text-sm text-[#5B607A]">Select at least one channel.</p>
        : estimate.loading ? <p role="status" className="text-sm text-[#5B607A]">Estimating reach…</p> : null}
      {estimate.error && <InlineAlert tone="error" title="Could not estimate reach">{estimate.error.message}</InlineAlert>}
      {estimate.data && <>
        {!!missingLanguages.length && <InlineAlert title="Recipients without compatible approved copy">
          <ul>{missingLanguages.map(([language, count]) =>
            <li key={language}>{languageName(language)} · {count} {count === 1 ? "recipient" : "recipients"}</li>)}</ul>
          <p>Choose English fallback under Send or schedule to reach these recipients, or add and approve compatible copy in <Link className="underline" href={`/campaigns/${campaign.id}?tab=templates`}>Campaign Templates</Link>.</p>
        </InlineAlert>}
        <dl className="grid gap-3 sm:grid-cols-3" aria-label="Estimated reach">
          <div className="rounded-lg bg-[#F4F3FB] p-3.5">
            <dt className="text-xs font-semibold text-[#5B607A]">Distinct recipients</dt>
            <dd className="text-2xl font-bold text-[#0F1222]">{estimate.data.unique_reachable_count}</dd>
          </div>
          {channels.map(channel => <div key={channel} className="rounded-lg border border-[#E3E1F1] p-3.5">
            <dt className="text-xs font-semibold text-[#5B607A]">{CHANNEL_LABEL[channel]} reach</dt>
            <dd className="text-2xl font-bold text-[#0F1222]">{estimate.data?.channels[channel]?.reachable_count ?? 0}</dd>
          </div>)}
        </dl>
        <p className="text-xs text-[#5B607A]">{estimate.data.eligible_segment_count} eligible segment members · {formatInstant(estimate.data.estimated_at)} IST</p>
        <div className="grid gap-3 sm:grid-cols-2">
          {channels.map(channel => {
            const counts = estimate.data?.channels[channel];
            if (!counts) return null;
            return <div key={channel} className="space-y-2 rounded-lg border border-[#E3E1F1] p-3.5 text-sm">
              <h3 className="font-semibold">{CHANNEL_LABEL[channel]} breakdown</h3>
              <p className="text-[#5B607A]">{counts.preferred_count} preferred language</p>
              {counts.fallback_count > 0 && <p className="text-[#5B607A]">{counts.fallback_count} English fallback</p>}
              {Object.entries(counts.by_selected_language).map(([code, count]) => <Badge key={code} className="mr-1" size="sm" showDot={false}>{languageName(code)} {count}</Badge>)}
              {channel === "SMS" && <p className="font-medium">{counts.sms_segments} estimated rendered SMS segments</p>}
              <p className="text-xs font-semibold text-[#5B607A]">Exclusions</p>
              {Object.entries(counts.excluded_by_reason).length ? <ul className="space-y-1">
                {Object.entries(counts.excluded_by_reason).map(([code, count]) => <li className="flex justify-between gap-2" key={code}><span>{reasonName(code)}</span><strong>{count}</strong></li>)}
              </ul> : <p className="text-[#5B607A]">No channel exclusions</p>}
              {!!Object.keys(counts.missing_placeholders ?? {}).length && <p>Resolve {Object.keys(counts.missing_placeholders ?? {}).join(", ")} in <Link className="underline" href={`/campaigns/${campaign.id}?tab=templates`}>Campaign Templates</Link> or the audience record, then approve the revised copy.</p>}
            </div>;
          })}
        </div>
      </>}
    </DistributionPanel>

    <DistributionPanel title="Approved language previews">
      {copyNotice && <InlineAlert tone="success" onDismiss={() => setCopyNotice("")}>{copyNotice}</InlineAlert>}
      {copyError && <InlineAlert tone="error" onDismiss={() => setCopyError("")}>{copyError}</InlineAlert>}
      {campaign.status !== "APPROVED" && <p className="text-sm text-[#5B607A]">Approved copy will appear here.</p>}
      {campaign.status === "APPROVED" && campaign.approval_summary?.copies.filter(copy => copy.usable).map(copy => {
        const key = `${copy.template_id}:${copy.language}`;
        const currentSubject = copyOverrides[key]?.subject ?? copy.subject;
        const currentBody = copyOverrides[key]?.body ?? copy.body;
        const canEditThisCopy = canDispatch && (canManageAll || copy.channel === "EMAIL" || copy.channel === "SMS" || copy.channel === "ANY");
        const isEditing = editingKey === key;
        return <details key={key} open={isEditing || undefined} className="rounded-lg border border-[#E3E1F1] px-4 py-3">
          <summary className="cursor-pointer text-sm font-semibold">
            {languageName(copy.language)} <Badge size="sm" showDot={false}>{copy.channel}</Badge>
          </summary>
          {isEditing ? (
            <form
              className="mt-3 space-y-3"
              onSubmit={async event => {
                event.preventDefault();
                setCopyError("");
                setCopyNotice("");
                setSavingCopy(true);
                try {
                  await updateApprovedCopy(campaign.id, {
                    template_id: copy.template_id,
                    language: copy.language,
                    subject: editSubject,
                    body: editBody,
                  });
                  setCopyOverrides(prev => ({ ...prev, [key]: { subject: editSubject, body: editBody } }));
                  setEditingKey(null);
                  setCopyNotice("Final preview updated and synced with the saved template.");
                  onRefresh?.();
                } catch (error) {
                  setCopyError(error instanceof Error ? error.message : "Could not save the updated copy.");
                } finally {
                  setSavingCopy(false);
                }
              }}
            >
              <label className={labelClass}>
                <span>Subject</span>
                <input
                  type="text"
                  className={controlClass}
                  value={editSubject}
                  maxLength={200}
                  disabled={savingCopy}
                  onChange={event => setEditSubject(event.target.value)}
                />
              </label>
              <label className={labelClass}>
                <span>Body</span>
                <textarea
                  className={`${controlClass} min-h-32 resize-y`}
                  value={editBody}
                  maxLength={10000}
                  disabled={savingCopy}
                  onChange={event => setEditBody(event.target.value)}
                />
              </label>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" size="sm" isLoading={savingCopy} disabled={!editBody.trim()}>Save changes</Button>
                <Button type="button" size="sm" variant="outline" disabled={savingCopy} onClick={() => { setEditingKey(null); setCopyError(""); }}>Cancel</Button>
              </div>
            </form>
          ) : (
            <div className="mt-3 space-y-2">
              {currentSubject && <p className="text-sm font-medium">{currentSubject}</p>}
              <p className="whitespace-pre-wrap break-words text-sm text-[#5B607A]">{currentBody}</p>
              {canEditThisCopy && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setCopyError("");
                    setCopyNotice("");
                    setEditSubject(currentSubject);
                    setEditBody(currentBody);
                    setEditingKey(key);
                  }}
                >
                  Edit copy
                </Button>
              )}
            </div>
          )}
        </details>;
      })}
    </DistributionPanel>

    {canDispatch && (
      <DistributionPanel title="Send or schedule">
        <fieldset disabled={!approved} className="space-y-4">
          <legend className="sr-only">Delivery timing</legend>
          <div className="flex flex-wrap gap-4 text-sm">
            <label className="inline-flex items-center gap-2"><input type="radio" name="distribution-timing" checked={timing === "now"} onChange={() => setTiming("now")} className="accent-[#6D4FD3]" />Send now</label>
            <label className="inline-flex items-center gap-2"><input type="radio" name="distribution-timing" checked={timing === "later"} onChange={() => setTiming("later")} className="accent-[#6D4FD3]" />Schedule for later</label>
          </div>
          {timing === "later" && <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <label className={labelClass}><span>Scheduled date and time</span><input type="datetime-local" className={controlClass} value={startsAt} onChange={event => setStartsAt(event.target.value)} /></label>
            <label className={labelClass}><span>Timezone</span><select className={controlClass} value={zone} onChange={event => setZone(event.target.value as ScheduleZone)}>
              {Object.entries(ZONES).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select></label>
            <label className={labelClass}><span>Repeat</span><select className={controlClass} value={cadence} onChange={event => setCadence(event.target.value as Cadence)}>
              <option value="ONCE">Once</option><option value="DAILY">Daily</option><option value="WEEKLY">Weekly</option>
            </select></label>
            {cadence !== "ONCE" && <label className={labelClass}><span>Occurrences (2–12)</span><input type="number" step={1} min={2} max={12} className={controlClass} value={occurrences} onChange={event => setOccurrences(event.target.value)} /></label>}
          </div>}
          {scheduleError && <InlineAlert tone="error">{scheduleError}</InlineAlert>}
          {(missingLanguages.length > 0 || fallbackToEnglish) && <div className="space-y-1 rounded-lg border border-[#E3E1F1] p-3">
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" className="size-4 accent-[#6D4FD3]" checked={fallbackToEnglish}
                onChange={event => setFallbackToEnglish(event.target.checked)} disabled={missingEnglish.length > 0} />
              Send in English anyway
            </label>
            <p className="text-xs text-[#5B607A]">Use approved English copy for eligible recipients without compatible copy. Their deliveries are skipped if this is off.</p>
            {missingEnglish.length > 0 && <p className="text-xs text-[#5B607A]">Approve English copy for {missingEnglish.map(channel => CHANNEL_LABEL[channel]).join(", ")} to enable this option.</p>}
          </div>}
          <Button type="button" onClick={reviewSchedule} disabled={!approved || channels.length === 0 || !providersReady || !estimate.data || !!estimate.error || (fallbackToEnglish && missingEnglish.length > 0)}>
            {timing === "now" ? "Review send now" : "Review schedule"}
          </Button>
        </fieldset>
      </DistributionPanel>
    )}

    {submission && <ConfirmActionDialog title={submission.payload.scheduled_at ? "Confirm schedule" : "Confirm send now"}
      description={submission.description} confirmLabel={submission.payload.scheduled_at ? "Schedule delivery" : "Queue delivery"}
      onClose={() => setSubmission(null)} onConfirm={async () => {
        pendingKey.current = requestIdentity(storageKey, submission.payload, pendingKey.current);
        const result = await submitSchedule(campaign.id, submission.payload, pendingKey.current.key);
        const first = result.occurrences.find(run => run.ordinal === 1);
        if (!first) throw new Error("The schedule returned without an occurrence.");
        startedRun.current = first.id;
        pendingKey.current = null;
        try { sessionStorage.removeItem(storageKey); } catch { /* Browser storage is optional. */ }
      }} onSuccess={() => {
        setSubmission(null);
        if (startedRun.current !== null) onScheduled(startedRun.current);
      }}>
      <p className="text-sm text-[#5B607A]">The worker resolves membership when the run starts and checks consent again before each attempt.</p>
      {submission.payload.fallback_to_english && <p className="text-sm text-[#5B607A]">Eligible recipients without compatible copy will receive the approved English version.</p>}
    </ConfirmActionDialog>}
  </div>;
}
