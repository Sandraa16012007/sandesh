"use client";

import { useEffect, useState } from "react";
import { skipToken } from "@reduxjs/toolkit/query";
import Link from "next/link";
import { useStore } from "react-redux";

import {
  useDraftHistoryInfiniteQuery,
  useGenerateDraftMutation,
  useRegenerateDraftMutation,
  useReviseDraftMutation,
  useStudioDraftQuery,
  type StudioApiError,
} from "@/api/ai-studio";
import { RefreshIcon, SparklesIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { getCampaignActions } from "@/features/campaigns/actions";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { formatDateTime } from "@/features/users/utils";
import { studioText as text } from "@/il8n/en/ai-studio";
import { useAppDispatch, useAppSelector, type RootState } from "@/lib/store";
import type { DraftRevision, GeneratedDraft, StudioGenerationOptions, StudioPromptType } from "@/types/ai-studio";
import type { Campaign, ChannelVariant } from "@/types/campaigns";
import { DraftPreview } from "./draft-preview";
import { selectStudioCopy, studioHref } from "./location";
import { fieldClass, panelClass } from "./styles";
import { draftWriteFinished, draftWriteStarted, type DraftOperation } from "./write-state";

const defaultChannels: ChannelVariant["channel"][] = ["EMAIL", "SMS", "WHATSAPP"];

export function ContentWorkspace({
  campaign,
  campaignMode = false,
  sourceId,
}: {
  campaign: Campaign;
  campaignMode?: boolean;
  sourceId?: number | null;
}) {
  const store = useStore<RootState>();
  const dispatch = useAppDispatch();
  const user = useAppSelector((state) => state.auth.user);
  const pending = useAppSelector((state) => state.draftWrites.byCampaign[campaign.id]?.pending);
  const quota = useAppSelector((state) => state.draftWrites.quota);
  const { canEditCopy: canEdit } = getCampaignActions(campaign, user);
  const [clock, setClock] = useState(Date.now);
  const [promptType, setPromptType] = useState<StudioPromptType | "">("");
  const [channel, setChannel] = useState<ChannelVariant["channel"] | "">("");
  const [channels, setChannels] = useState<ChannelVariant["channel"][] | null>(null);
  const [tone, setTone] = useState("");
  const [instructions, setInstructions] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [savedDraft, setSavedDraft] = useState<GeneratedDraft | null>(null);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(null);
  const [notice, setNotice] = useState("");

  const history = useDraftHistoryInfiniteQuery(campaign.id, { refetchOnMountOrArgChange: 30 });
  const pages = history.currentData?.pages ?? [];
  const versions = [...new Map(pages.flatMap((page) => page.results.map((version) => [version.id, version]))).values()];
  const draftId = (campaignMode ? selectedId : sourceId) ?? versions[0]?.id;
  const known = versions.find((version) => version.id === draftId) ?? (savedDraft?.id === draftId ? savedDraft : null);
  const pinned = useStudioDraftQuery(draftId && !known && history.currentData ? { campaignId: campaign.id, draftId } : skipToken);
  const draft = known ?? pinned.currentData;
  const isPrevious = versions.some((version) => version.parent_id === draftId);
  const canRevise = Boolean(draft && canEdit && !isPrevious && !history.isFetching && !history.isError);
  const quotaSeconds = Math.max(0, Math.ceil((quota.until - Math.max(clock, quota.startedAt)) / 1000));
  const generatingDisabled = !canEdit || !!pending || quotaSeconds > 0 || editing;
  const [generate] = useGenerateDraftMutation();
  const [regenerate] = useRegenerateDraftMutation();
  const [revise] = useReviseDraftMutation();

  function selectDraft(id: number) {
    if (campaignMode) setSelectedId(id);
    else selectStudioCopy({ source: id, copy: null }, undefined, campaign.id);
  }

  useEffect(() => {
    if (!quota.until) return;
    const tick = () => setClock(Date.now());
    const interval = window.setInterval(tick, 250);
    const timeout = window.setTimeout(() => {
      window.clearInterval(interval);
      tick();
    }, Math.max(0, quota.until - Date.now()));
    return () => {
      window.clearInterval(interval);
      window.clearTimeout(timeout);
    };
  }, [quota.until]);

  const options: StudioGenerationOptions = {
    ...(promptType && { prompt_type: promptType }),
    ...(channel && { channels: [channel] }),
    ...(channels && { channels: channels.length ? channels : defaultChannels }),
    ...(tone && { tone }),
    ...(instructions.trim() && { instructions: instructions.trim() }),
  };

  async function write(operation: DraftOperation, revision: DraftRevision = {}) {
    const state = store.getState().draftWrites;
    const lastRequest = state.byCampaign[campaign.id];
    if (!canEdit || lastRequest?.pending) return;
    if (operation !== "revise" && (editing || state.quota.until > Date.now())) return;
    if (operation !== "generate" && (!draft || !canRevise)) return;

    const signature = JSON.stringify([operation, operation === "generate" ? null : draft?.id, operation === "revise" ? revision : options]);
    const idempotencyKey = lastRequest?.signature === signature
      ? lastRequest.key
      : crypto.getRandomValues(new Uint32Array(4)).join("-");
    dispatch(draftWriteStarted({ campaignId: campaign.id, signature, key: idempotencyKey, pending: operation }));
    setError(null);
    setNotice("");
    const request = { campaignId: campaign.id, idempotencyKey };
    const target = { ...request, draftId: draft?.id ?? 0 };
    let keepKey = false;
    let cooldown: RootState["draftWrites"]["quota"] | undefined;

    try {
      const saved = await (
        operation === "regenerate" ? regenerate({ ...target, options }) :
        operation === "revise" ? revise({ ...target, revision }) :
        generate({ ...request, options: operation === "generate" ? options : { ...options, action_type: operation } })
      ).unwrap();
      setSavedDraft(saved);
      selectDraft(saved.id);
      setEditing(false);
      setNotice(operation === "revise" ? text.saved : operation === "regenerate" ? text.regenerated : text.generated);
    } catch (failure) {
      const issue = failure as Partial<StudioApiError>;
      keepKey = !issue.status || issue.status === 429 || issue.status >= 500;
      const projectQuota = issue.code === "gemini_quota_exhausted";
      if (issue.status === 429 && operation !== "revise" && (issue.retryAfter || !projectQuota)) {
        const startedAt = Date.now();
        cooldown = { startedAt, until: startedAt + (issue.retryAfter ?? 60) * 1000 };
      }
      if (!cooldown || projectQuota) {
        const fields = Object.values(issue.details ?? {}).flat().filter(Boolean);
        let message = fields.join(" ") || issue.message || text.unknownError;
        if (issue.code === "stale_version") message = text.stale;
        if (operation !== "revise" && issue.code === "network_error") message = text.generationDisconnected;
        if (operation !== "revise" && issue.code === "timeout") message = text.generationTimeout;
        setError({
          title: projectQuota ? "Gemini project quota reached" : operation === "revise" ? text.writeError : text.generationError,
          message,
        });
      }
    } finally {
      dispatch(draftWriteFinished({ campaignId: campaign.id, key: idempotencyKey, keepKey, quota: cooldown }));
    }
  }

  return (
    <div className="space-y-4">
      {quotaSeconds > 0 && <InlineAlert tone="info" title={text.quota}><span aria-live="off">{text.quotaWait(quotaSeconds)}</span></InlineAlert>}
      {error && <InlineAlert tone="error" title={error.title}>{error.message}</InlineAlert>}
      {notice && <InlineAlert tone="success" title={notice}>{draft && text.version(draft.version)}</InlineAlert>}

      <div className="grid items-start gap-4 xl:grid-cols-[minmax(17rem,1fr)_minmax(0,1.65fr)]">
        <div className="min-w-0 space-y-4">
          <section className={panelClass} aria-labelledby="draft-setup-title">
            <h2 id="draft-setup-title" className="font-semibold">{text.compose}</h2>
            <p className="mt-1 text-sm text-[#5B607A]">{text.composeHelp}</p>

            {!canEdit ? (
              <InlineAlert title={text.readOnly} className="mt-4">
                {campaign.status === "DRAFT" ? text.ownership : text.draftOnly}
              </InlineAlert>
            ) : (
              <form onSubmit={(event) => { event.preventDefault(); void write("generate"); }} className="mt-4 space-y-4">
                <label className="block text-sm font-semibold">
                  {text.contentType}
                  <select className={fieldClass} value={promptType} onChange={(event) => setPromptType(event.target.value as typeof promptType)} disabled={!!pending}>
                    <option value="">{text.defaultType}</option>
                    {Object.entries(text.promptTypes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                  </select>
                </label>
                {campaignMode ? (
                  <>
                    <fieldset>
                      <legend className="text-sm font-semibold">{text.channelHint}</legend>
                      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-2">
                        {(Object.keys(text.channels) as ChannelVariant["channel"][]).map((value) => (
                          <label key={value} className="flex items-center gap-1.5 text-sm">
                            <input
                              type="checkbox"
                              checked={(channels ?? defaultChannels).includes(value)}
                              disabled={!!pending}
                              onChange={(event) => {
                                const selected = channels ?? defaultChannels;
                                setChannels(event.target.checked ? [...selected, value] : selected.filter((item) => item !== value));
                              }}
                              className="accent-[#6D4FD3]"
                            />
                            {text.channels[value]}
                          </label>
                        ))}
                      </div>
                    </fieldset>
                    <label className="block text-sm font-semibold">
                      {text.tone}
                      <select className={fieldClass} value={tone} onChange={(event) => setTone(event.target.value)} disabled={!!pending}>
                        <option value="">{text.defaultTone}</option>
                        {Object.entries(text.tones).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                      </select>
                    </label>
                  </>
                ) : (
                  <label className="block text-sm font-semibold">
                    {text.channelHint}
                    <select className={fieldClass} value={channel} onChange={(event) => setChannel(event.target.value as typeof channel)} disabled={!!pending}>
                      <option value="">{text.defaultChannels}</option>
                      {Object.entries(text.channels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                    </select>
                  </label>
                )}
                <label className="block text-sm font-semibold">
                  {text.instructions}
                  <textarea
                    value={instructions}
                    onChange={(event) => setInstructions(event.target.value)}
                    disabled={!!pending}
                    maxLength={text.limits.instructions}
                    placeholder={text.instructionsPlaceholder}
                    className={`${fieldClass} min-h-24 resize-y`}
                  />
                </label>
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" isLoading={pending === "generate"} disabled={generatingDisabled}>
                    {pending !== "generate" && <SparklesIcon size={16} />}
                    {pending === "generate" ? text.generating : campaignMode ? text.generateCampaign : text.generate}
                  </Button>
                  {campaignMode && draft && (
                    <>
                      <Button type="button" variant="outline" isLoading={pending === "shorten"} disabled={generatingDisabled || !canRevise} onClick={() => void write("shorten")}>{text.shorten}</Button>
                      <Button type="button" variant="outline" isLoading={pending === "expand"} disabled={generatingDisabled || !canRevise} onClick={() => void write("expand")}>{text.expand}</Button>
                    </>
                  )}
                  <Button
                    type="button"
                    variant="outline"
                    isLoading={pending === "regenerate"}
                    disabled={generatingDisabled || !canRevise}
                    onClick={() => void write("regenerate")}
                  >
                    {pending !== "regenerate" && <RefreshIcon size={15} />}
                    {pending === "regenerate" ? text.regenerating : text.regenerate}
                  </Button>
                </div>
                {draft && <p className="text-xs text-[#5B607A]">{text.regenerateHelp}</p>}
              </form>
            )}
          </section>

          <section className={panelClass} aria-labelledby="draft-history-title">
            <h2 id="draft-history-title" className="font-semibold">{text.history}</h2>
            {history.isLoading && <p role="status" className="mt-3 text-sm text-[#5B607A]">{text.historyLoading}</p>}
            {history.isError && (
              <InlineAlert tone="error" title={text.historyError} className="mt-3">
                {history.error?.message && <p>{history.error.message}</p>}
                <Button className="mt-2" variant="outline" size="sm" onClick={() => void history.refetch()}>{text.retry}</Button>
              </InlineAlert>
            )}
            {!history.isLoading && !history.isError && !versions.length && <p className="mt-3 text-sm text-[#5B607A]">{text.noDrafts}</p>}
            {versions.length > 0 && (
              <ul className="mt-3 max-h-72 space-y-1.5 overflow-y-auto">
                {versions.map((version) => (
                  <li key={version.id}>
                    <button
                      type="button"
                      aria-current={draftId === version.id ? "true" : undefined}
                      className={`block w-full rounded-lg border p-2.5 text-left text-sm disabled:opacity-60 ${
                        draftId === version.id ? "border-[#D8CCF5] bg-[#F5F3FF]" : "border-[#E3E1F1] hover:bg-[#F4F3FB]"
                      }`}
                      disabled={!!pending || editing}
                      onClick={() => { selectDraft(version.id); setError(null); setNotice(""); }}
                    >
                      <span className="block truncate font-semibold">{version.campaign_title}</span>
                      <span className="mt-0.5 block text-xs text-[#5B607A]">
                        {text.version(version.version)} · {text.operation[version.operation]} · {formatDateTime(version.created_at)}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {history.hasNextPage && (
              <Button className="mt-3" size="sm" variant="outline" isLoading={history.isFetchingNextPage} onClick={() => void history.fetchNextPage()}>
                {history.isFetchingNextPage ? text.loadingMore : text.more}
              </Button>
            )}
          </section>
        </div>
        <section className={panelClass} aria-labelledby="draft-preview-title">
          <h2 id="draft-preview-title" className="font-semibold">{text.preview}</h2>
          {draft?.provider === "gemini" && <p className="mt-1 text-xs text-[#5B607A]">Generated with Gemini · {draft.model}</p>}
          {draft?.provider === "mock" && <p className="mt-1 text-xs text-[#5B607A]">Generated with the mock provider</p>}
          {draft && <div className="mt-2">
            {campaignMode ? <Link className="text-sm font-semibold text-[#6D4FD3] hover:underline"
              href={studioHref(campaign.id, "quality", { source: draft.id, copy: draft.id })}>Open in Quality &amp; Review</Link>
              : <Button type="button" variant="outline" size="sm" onClick={() => selectStudioCopy({ source: draft.id, copy: draft.id }, "quality")}>
                Open in Quality &amp; Review
              </Button>}
          </div>}
          {draft ? (
            <DraftPreview
              key={draft.id}
              draft={draft}
              editing={editing}
              canEdit={canRevise}
              isPrevious={isPrevious}
              pending={Boolean(pending)}
              saving={pending === "revise"}
              onEdit={() => { setEditing(true); setError(null); setNotice(""); }}
              onDiscard={() => { setEditing(false); setError(null); }}
              onSave={(revision) => void write("revise", revision)}
            />
          ) : (
            <p role={history.isLoading ? "status" : undefined} className="mt-3 text-sm text-[#5B607A]">
              {history.isLoading || pinned.isFetching ? text.draftLoading : pinned.isError ? "Selected draft could not be loaded." : text.previewEmpty}
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
