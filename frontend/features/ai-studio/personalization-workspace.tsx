"use client";

import { skipToken } from "@reduxjs/toolkit/query";
import { useEffect, useState } from "react";

import {
  aiStudioApi, useDraftHistoryInfiniteQuery, useLazyAnalyzeCopyQuery, useOptimizationHistoryInfiniteQuery,
  useOptimizeCopyMutation, usePersonalizationHistoryInfiniteQuery, usePersonalizeDraftMutation,
  useStudioDraftQuery, useStudioSegmentsQuery, useTranslationHistoryInfiniteQuery, type StudioApiError,
} from "@/api/ai-studio";
import { Button } from "@/components/ui/button";
import { getCampaignActions } from "@/features/campaigns/actions";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { formatDateTime } from "@/features/users/utils";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { studioText } from "@/il8n/en/ai-studio";
import { hasPermission } from "@/lib/permissions";
import { useAppSelector } from "@/lib/store";
import type {
  AnalysisLanguage, CampaignTranslation, GeneratedDraft, OptimizationOptions, OptimizedDraft, PersonalizedDraft,
  PrimaryCopy, ToneReport,
} from "@/types/ai-studio";
import type { Campaign } from "@/types/campaigns";
import { selectStudioCopy } from "./location";
import { fieldClass, panelClass } from "./styles";

type SourceCopy = GeneratedDraft | PersonalizedDraft | CampaignTranslation;
const muted = "text-sm text-[#5B607A]";
const heading = "text-base font-semibold text-[#0F1222]";
const languageNames: Record<AnalysisLanguage, string> = {
  en: "English", hi: "Hindi", ml: "Malayalam", bn: "Bengali", mr: "Marathi",
};
const toneLabels: Record<keyof ToneReport, string> = {
  urgency: "Urgency", formality: "Formality", clarity: "Clarity", empathy: "Empathy", actionable_language: "Actionable language",
};
const toneKeys = Object.keys(toneLabels) as (keyof ToneReport)[];
const sentimentMethods = {
  multilingual_model: "Local multilingual model",
  english_rules: "English rules",
  translated_english_rules: "English rules after local translation",
  unavailable: "Sentiment unavailable",
} as const;

function historyItems<T extends { id: number }>(pages?: { results: T[] }[]) {
  return [...new Map(pages?.flatMap(({ results }) => results.map((item) => [item.id, item] as const))).values()];
}

function errorText(error: unknown, fallback: string) {
  const failure = error as StudioApiError | undefined;
  if (failure?.retryAfter) return `Gemini quota reached. Try again in ${failure.retryAfter} seconds.`;
  return failure?.message || fallback;
}

function MoreVersions({ loading, onClick }: { loading: boolean; onClick: () => void }) {
  return <Button size="sm" variant="outline" disabled={loading} onClick={onClick}>{loading ? studioText.loadingMore : studioText.more}</Button>;
}

export function PersonalizationWorkspace({ campaign, sourceId, analysisId, optimizationId }: {
  campaign: Campaign; sourceId?: number | null; analysisId?: number | null; optimizationId?: number | null;
}) {
  const user = useAppSelector((state) => state.auth.user);
  const { canEditCopy: canEdit } = getCampaignActions(campaign, user);
  const canChooseSegments = hasPermission(user, "segments.view");
  const history = useDraftHistoryInfiniteQuery(campaign.id, { refetchOnMountOrArgChange: true });
  const drafts = historyItems(history.currentData?.pages);
  const inHistory = drafts.find(({ id }) => id === sourceId);
  const pinned = useStudioDraftQuery(sourceId && !inHistory && history.currentData ? { campaignId: campaign.id, draftId: sourceId } : skipToken);
  const source = sourceId ? inHistory ?? pinned.currentData : drafts[0];
  const sources = pinned.currentData ? [pinned.currentData, ...drafts] : drafts;
  const stale = drafts.some(({ parent_id }) => parent_id === source?.id) || source?.category !== campaign.category;

  return (
    <div className="space-y-4">
      <section className={`${panelClass} space-y-3`}>
        <h2 className={heading}>Audience personalization</h2>
        {sources.length > 0 ? (
          <label className="block max-w-xl text-sm font-semibold">
            Source draft
            <select className={fieldClass} value={source?.id ?? ""}
              onChange={(event) => selectStudioCopy({ source: Number(event.target.value) })}>
              {!source && <option value="">Choose a source draft</option>}
              {sources.map((draft) => (
                <option key={draft.id} value={draft.id}>
                  {draft.campaign_title} · v{draft.version} · {formatDateTime(draft.created_at)}
                </option>
              ))}
            </select>
          </label>
        ) : !history.isError && <p className={muted} role="status">
          {history.isFetching || pinned.isFetching ? studioText.historyLoading : studioText.noDrafts}</p>}
        {pinned.isError && <InlineAlert tone="error">The selected source could not be loaded. Choose another draft.</InlineAlert>}
        {history.isError && (
          <InlineAlert tone="error" title={studioText.historyError}>
            <Button size="sm" variant="outline" onClick={() => void history.refetch()}>{studioText.retry}</Button>
          </InlineAlert>
        )}
        {history.hasNextPage && <MoreVersions loading={history.isFetching} onClick={() => void history.fetchNextPage()} />}
        {source && stale && <InlineAlert>Choose a current source draft to generate or edit variations.</InlineAlert>}
        {source && !canEdit && <p className={muted}>You can review saved copy and run analysis. Editing requires access to this draft campaign.</p>}
      </section>
      {source && <AudienceCopies key={source.id} source={source} canEdit={canEdit && !stale && !history.isError}
        canChooseSegments={canChooseSegments} analysisId={analysisId} optimizationId={optimizationId} />}
    </div>
  );
}

function AudienceCopies({ source, canEdit, canChooseSegments, analysisId, optimizationId }: {
  source: GeneratedDraft; canEdit: boolean; canChooseSegments: boolean;
  analysisId?: number | null; optimizationId?: number | null;
}) {
  const ref = { campaignId: source.campaign_id, draftId: source.id };
  const history = usePersonalizationHistoryInfiniteQuery(ref);
  const translations = useTranslationHistoryInfiniteQuery(ref);
  const variants = historyItems(history.currentData?.pages);
  const translated = historyItems(translations.currentData?.pages);
  const [created, setCreated] = useState<PersonalizedDraft[]>([]);
  const variations = [...new Map([...created, ...variants].map((item) => [item.id, item])).values()];
  const pinned = analysisId && analysisId !== source.id ? [...variations, ...translated].find(({ id }) => id === analysisId) : null;
  const active = pinned ?? source;
  const superseded = variations.some(({ parent_id }) => parent_id === active.id)
    || ("translation_source_id" in active && (active.stale || !active.is_latest));
  const loading = history.isFetching || translations.isFetching;
  const moreVariations = history.hasNextPage && !history.isFetching && !history.isError;
  const moreTranslations = translations.hasNextPage && !translations.isFetching && !translations.isError;
  const loadVariations = history.fetchNextPage;
  const loadTranslations = translations.fetchNextPage;
  useEffect(() => {
    if (!analysisId || analysisId === source.id || pinned) return;
    if (moreVariations) void loadVariations();
    if (moreTranslations) void loadTranslations();
  }, [analysisId, source.id, pinned, moreVariations, moreTranslations, loadVariations, loadTranslations]);

  function selectAnalysis(id: number) {
    selectStudioCopy({ source: source.id, analysis: id, optimization: null }, undefined, source.campaign_id);
  }

  return (
    <>
      {canEdit && canChooseSegments && (
        <SegmentPicker source={source} onCreated={(results) => {
          setCreated(results);
          if (results.length) selectAnalysis(results[0].id);
        }} />
      )}
      <section className={`${panelClass} space-y-3`}>
        <label className="block max-w-xl text-sm font-semibold">
          Copy to review
          <select className={fieldClass} value={active.id} onChange={(event) => selectAnalysis(Number(event.target.value))}>
            <option value={source.id}>Source draft · English</option>
            {variations.length > 0 && <optgroup label="Audience variations">
              {variations.map((draft) => (
                <option value={draft.id} key={draft.id}>
                  {draft.audience_profile.group.replaceAll("_", " ")} · Segment #{draft.segment_id} · v{draft.version}
                </option>
              ))}
            </optgroup>}
            {translated.length > 0 && <optgroup label="Saved translations">
              {translated.map((draft) => (
                <option key={draft.id} value={draft.id}>
                  {languageNames[draft.language]} · v{draft.version}{draft.provider === "mock" ? " · Mock" : ""}
                </option>
              ))}
            </optgroup>}
          </select>
        </label>
        {loading && <p role="status" className={muted}>Loading saved copy…</p>}
        {(history.isError || translations.isError) && (
          <InlineAlert tone="error" title="Some saved copy could not be loaded.">
            <Button size="sm" variant="outline" onClick={() => {
              if (history.isError) void history.refetch();
              if (translations.isError) void translations.refetch();
            }}>{studioText.retry}</Button>
          </InlineAlert>
        )}
        {history.hasNextPage && <Button size="sm" variant="outline" disabled={loading}
          onClick={() => void history.fetchNextPage()}>More variations</Button>}
        {translations.hasNextPage && <Button size="sm" variant="outline" disabled={loading}
          onClick={() => void translations.fetchNextPage()}>More translations</Button>}
        {superseded && <p className={muted}>This is an earlier copy revision. Select the latest version to edit.</p>}
      </section>
      <OptimizationWorkspace key={active.id} source={active} rootId={source.id} canEdit={canEdit && !superseded}
        optimizationId={optimizationId} />
    </>
  );
}

function SegmentPicker({ source, onCreated }: { source: GeneratedDraft; onCreated: (results: PersonalizedDraft[]) => void }) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Record<number, string>>({});
  const [failure, setFailure] = useState("");
  const searchTerm = useDebouncedValue(search.trim());
  const segments = useStudioSegmentsQuery({ search: searchTerm, page });
  const [create, creating] = usePersonalizeDraftMutation();
  const choices = Object.entries(selected);

  async function generate() {
    setFailure("");
    try {
      const { results } = await create({
        campaignId: source.campaign_id, draftId: source.id, segmentIds: choices.map(([id]) => Number(id)),
      }).unwrap();
      onCreated(results);
    } catch (error) {
      setFailure(errorText(error, "Audience variations could not be generated."));
    }
  }

  return (
    <section className={`${panelClass} space-y-3`}>
      <h3 className={heading}>Generate audience variations</h3>
      <label className="block max-w-md text-sm font-semibold">
        Find an active segment
        <input type="search" className={fieldClass} value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} />
      </label>
      {segments.isFetching && <p className={muted} role="status">Loading active segments…</p>}
      {segments.isError && <InlineAlert tone="error" title="Segments could not be loaded.">
        <Button size="sm" variant="outline" onClick={() => void segments.refetch()}>{studioText.retry}</Button>
      </InlineAlert>}
      {segments.currentData && !segments.currentData.results.length && <p className={muted}>No active segments match this search.</p>}
      <div className="grid gap-2 sm:grid-cols-2">
        {segments.currentData?.results.map(({ id, name }) => (
          <label key={id} className="flex items-start gap-2 rounded-lg border px-3 py-2 text-sm">
            <input className="mt-0.5 accent-[#6D4FD3]" type="checkbox" checked={id in selected}
              disabled={creating.isLoading || (!(id in selected) && choices.length >= 10)}
              onChange={(event) => {
                if (event.target.checked) setSelected({ ...selected, [id]: name });
                else setSelected(Object.fromEntries(choices.filter(([key]) => Number(key) !== id)));
              }} />
            <span className="min-w-0 break-words">{name}</span>
          </label>
        ))}
      </div>
      {(segments.currentData?.previous || segments.currentData?.next) && <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" disabled={!segments.currentData.previous || segments.isFetching}
          onClick={() => setPage(page - 1)}>{studioText.previous}</Button>
        <Button size="sm" variant="outline" disabled={!segments.currentData.next || segments.isFetching}
          onClick={() => setPage(page + 1)}>{studioText.next}</Button>
      </div>}
      {choices.length > 0 && <div className="flex flex-wrap items-center gap-2 text-sm text-[#5B607A]">
        <span>{choices.length} of 10 selected</span>
        {choices.map(([id, name]) => <button key={id} type="button" aria-label={`Remove ${name}`} disabled={creating.isLoading}
          className="rounded-full border bg-[#F5F3FF] px-2.5 py-1 text-[#5B3FBD] hover:bg-[#E9E2FB]"
          onClick={() => setSelected(Object.fromEntries(choices.filter(([key]) => key !== id)))}>{name} ×</button>)}
      </div>}
      {failure && <InlineAlert tone="error">{failure}</InlineAlert>}
      <Button size="sm" disabled={!choices.length || creating.isLoading} onClick={() => void generate()}>
        {creating.isLoading ? "Generating variations…" : "Generate variations"}
      </Button>
    </section>
  );
}

function OptimizationWorkspace({ source, rootId, canEdit, optimizationId }: {
  source: SourceCopy; rootId: number; canEdit: boolean; optimizationId?: number | null;
}) {
  const ref = { campaignId: source.campaign_id, draftId: source.id };
  const history = useOptimizationHistoryInfiniteQuery(ref);
  const versions = historyItems(history.currentData?.pages);
  const [saved, setSaved] = useState<OptimizedDraft>();
  const [editor, setEditor] = useState<PrimaryCopy>();
  const [failure, setFailure] = useState("");
  const [pendingKey, setPendingKey] = useState<{ options: string; key: string }>();
  const [showGemini, setShowGemini] = useState(false);
  const [optimize, status] = useOptimizeCopyMutation();
  const options = [...new Map([...versions, ...(saved ? [saved] : [])].map((version) => [version.id, version])).values()]
    .sort((a, b) => b.version - a.version);
  const optimized = options.find(({ id }) => id === optimizationId);
  const display = optimized ?? source;
  const language = "language" in display ? display.language : "en";
  const current = options[0];
  const canWrite = canEdit && history.isSuccess && !history.isFetching;
  const editable = canWrite && (!current || current.id === display.id);
  const more = history.hasNextPage && !history.isFetching && !history.isError;
  const load = history.fetchNextPage;
  useEffect(() => {
    if (optimizationId && optimizationId !== source.id && !optimized && more) void load();
  }, [optimizationId, source.id, optimized, more, load]);

  async function save(options: OptimizationOptions) {
    setFailure("");
    const signature = JSON.stringify(options);
    const key = pendingKey?.options === signature ? pendingKey.key : crypto.getRandomValues(new Uint32Array(4)).join("-");
    setPendingKey({ options: signature, key });
    try {
      const updated = await optimize({ ...ref, options, idempotencyKey: key }).unwrap();
      setSaved(updated);
      selectStudioCopy({ source: rootId, analysis: source.id, optimization: updated.id }, undefined, source.campaign_id);
      setEditor(undefined);
      setShowGemini(false);
      setPendingKey(undefined);
    } catch (error) {
      setFailure(errorText(error, "The optimization could not be saved."));
    }
  }

  return (
    <>
      <section className={`${panelClass} space-y-4`}>
        <h3 className={heading}>Copy and version history</h3>
        <label className="block max-w-xl text-sm font-semibold">
          Optimization version
          <select className={fieldClass} value={display.id} disabled={status.isLoading} onChange={(event) => {
            selectStudioCopy({ source: rootId, analysis: source.id, optimization: Number(event.target.value) });
            setEditor(undefined); setFailure(""); setShowGemini(false);
          }}>
            <option value={source.id}>Original selected copy</option>
            {options.map((version) => <option key={version.id} value={version.id}>v{version.version} · {version.method}</option>)}
          </select>
        </label>
        {history.isFetching && <p role="status" className={muted}>Loading optimization history…</p>}
        {history.hasNextPage && <MoreVersions loading={history.isFetching} onClick={() => void history.fetchNextPage()} />}
        {history.isError && <InlineAlert tone="error" title="Optimization history could not be loaded.">
          <Button size="sm" variant="outline" onClick={() => void history.refetch()}>{studioText.retry}</Button>
        </InlineAlert>}
        {optimized ? <CopyComparison version={optimized} /> : <CopyPreview copy={display} language={language} />}
        <Button type="button" size="sm" variant="outline" onClick={() => selectStudioCopy({
          source: rootId, analysis: source.id, optimization: optimized?.id ?? null, copy: display.id,
        }, "quality")}>Open in Quality &amp; Review</Button>
        {canWrite && <div className="flex flex-wrap gap-2">
          <Button size="sm" disabled={status.isLoading || Boolean(editor)} onClick={() => void save({ method: "local" })}>
            Apply local style edits
          </Button>
          {editable && <Button size="sm" variant="outline" disabled={status.isLoading || Boolean(editor)}
            onClick={() => { setShowGemini(false); setEditor({ subject: display.subject, content: display.content }); }}>Edit copy</Button>}
          <Button size="sm" variant="outline" disabled={status.isLoading || Boolean(editor)}
            onClick={() => setShowGemini(!showGemini)}>Gemini-assisted edit</Button>
        </div>}
        {showGemini && <InlineAlert>
          Gemini can choose from eligible style edits using one shared quota slot. Only the category, language and edit options are sent.
          <Button className="mt-2" size="sm" variant="outline" disabled={status.isLoading || !canWrite}
            onClick={() => void save({ method: "gemini" })}>Confirm Gemini edit</Button>
        </InlineAlert>}
        {editor && <form className="space-y-3" onSubmit={(event) => {
          event.preventDefault();
          void save({ method: "manual", copy: editor, ...(optimized && { parent_id: optimized.id }) });
        }}>
          <label className="block text-sm font-semibold">Subject
            <input required className={fieldClass} value={editor.subject} maxLength={Math.max(200, display.subject.length)} lang={language}
              onChange={(event) => setEditor({ ...editor, subject: event.target.value })} />
          </label>
          <label className="block text-sm font-semibold">Message
            <textarea required rows={7} className={fieldClass} value={editor.content} maxLength={10000} lang={language}
              onChange={(event) => setEditor({ ...editor, content: event.target.value })} />
          </label>
          <div className="flex gap-2">
            <Button size="sm" type="submit" disabled={status.isLoading || !editable}>Save revision</Button>
            <Button size="sm" type="button" variant="outline" disabled={status.isLoading} onClick={() => setEditor(undefined)}>Cancel</Button>
          </div>
        </form>}
        {status.isLoading && <p role="status" className={muted}>Saving copy version…</p>}
        {failure && <InlineAlert tone="error">{failure}</InlineAlert>}
      </section>
      <AnalysisPanel key={display.id} campaignId={source.campaign_id} contentId={display.id} />
    </>
  );
}

function CopyPreview({ copy, language }: { copy: PrimaryCopy; language: AnalysisLanguage }) {
  return (
    <div lang={language} className="min-w-0 rounded-xl border bg-[#F9F8FD] p-4 text-sm">
      <p className="break-words font-semibold">{copy.subject}</p>
      <p className="mt-2 whitespace-pre-wrap break-words text-[#333A56]">{copy.content}</p>
    </div>
  );
}

function CopyComparison({ version }: { version: OptimizedDraft }) {
  const { before, after, before_tone: beforeTone, after_tone: afterTone, changed_fields: changed } = version.comparison;
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <div className="space-y-1"><h4 className={heading}>Before</h4><CopyPreview copy={before} language={version.language} /></div>
        <div className="space-y-1"><h4 className={heading}>After</h4><CopyPreview copy={after} language={version.language} /></div>
      </div>
      <p className={muted}>Changed fields · {changed.map((field) => field === "content" ? "message" : field).join(", ")}</p>
      {beforeTone && afterTone && (
        <dl className="grid gap-x-4 gap-y-2 sm:grid-cols-2">
          {toneKeys.map((key) => <div key={key} className="flex justify-between gap-3 rounded-lg border px-3 py-2 text-sm">
            <dt>{toneLabels[key]}</dt><dd className="capitalize text-[#5B607A]">{beforeTone[key].level} → {afterTone[key].level}</dd>
          </div>)}
        </dl>
      )}
    </div>
  );
}

function AnalysisPanel({ campaignId, contentId }: { campaignId: number; contentId: number }) {
  const [analyze, query] = useLazyAnalyzeCopyQuery();
  const { currentData: saved } = aiStudioApi.endpoints.analyzeCopy.useQueryState({ campaignId, draftId: contentId });
  const result = query.currentData ?? saved;
  const run = () => void analyze({ campaignId, draftId: contentId });
  return (
    <section className={`${panelClass} space-y-4`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className={heading}>Sentiment and tone</h3>
          <p className={muted}>Writing signals for human review of the selected subject and message.</p>
        </div>
        <Button size="sm" variant="outline" disabled={query.isFetching} onClick={run}>
          {query.isFetching ? "Analyzing…" : result ? "Refresh analysis" : "Analyze copy"}
        </Button>
      </div>
      {query.isError && <InlineAlert tone="error">{errorText(query.error, "The copy could not be analyzed.")}</InlineAlert>}
      {result && <>
        <div className="rounded-xl border bg-[#F5F3FF] p-3 text-sm">
          <p className="font-semibold capitalize">{result.sentiment.label} sentiment</p>
          <p className="mt-1 text-[#5B607A]">{sentimentMethods[result.sentiment.method]} · {languageNames[result.sentiment.analysis_language]}</p>
          {result.sentiment.confidence !== null && <p className="mt-1 text-[#5B607A]">
            Uncalibrated model score · {Math.round(result.sentiment.confidence * 100)}%
          </p>}
          {[...result.sentiment.limitations, ...result.limitations].map((item) => <p key={item} className="mt-1 text-[#5B607A]">{item}</p>)}
        </div>
        <dl className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {toneKeys.map((key) => <div key={key} className="rounded-lg border p-3 text-sm">
            <dt className="font-semibold">{toneLabels[key]}</dt>
            <dd className="mt-1 font-medium capitalize text-[#5B3FBD]">{result.tone[key].level}</dd>
            <dd className="mt-1 text-[#5B607A]">{result.tone[key].evidence} {result.tone[key].guidance}</dd>
          </div>)}
        </dl>
        {result.suggestions.length > 0 && <div>
          <h4 className={heading}>Suggestions</h4>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#333A56]">
            {result.suggestions.map(({ code, guidance, auto_applicable: automatic }) => (
              <li key={code}>{guidance}{automatic && <span className="ml-2 text-[#5B3FBD]">Local edit</span>}</li>
            ))}
          </ul>
        </div>}
      </>}
    </section>
  );
}
