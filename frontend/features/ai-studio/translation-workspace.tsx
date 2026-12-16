"use client";

import { skipToken } from "@reduxjs/toolkit/query";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import {
  aiStudioApi, useDraftHistoryInfiniteQuery, useStudioDraftQuery, useTranslateDraftMutation,
  useStudioTranslationQuery, useTranslationHistoryInfiniteQuery, type StudioApiError,
} from "@/api/ai-studio";
import { Button } from "@/components/ui/button";
import { getCampaignActions } from "@/features/campaigns/actions";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { formatDateTime } from "@/features/users/utils";
import { studioText as studio, translationText as text } from "@/il8n/en/ai-studio";
import { hasPermission } from "@/lib/permissions";
import { useAppSelector } from "@/lib/store";
import type { CampaignTranslation, GeneratedDraft, TranslationLanguage } from "@/types/ai-studio";
import type { Campaign } from "@/types/campaigns";
import { positiveId, selectStudioCopy } from "./location";
import { fieldClass, panelClass } from "./styles";
import { TranslationComparison } from "./translation-comparison";

const languages = Object.keys(text.nativeNames) as TranslationLanguage[];
const secondaryText = "text-sm text-[#5B607A]";

export function TranslationWorkspace({ campaign }: { campaign: Campaign }) {
  const params = useSearchParams();
  const user = useAppSelector((state) => state.auth.user);
  const { canEditCopy: canEdit } = getCampaignActions(campaign, user);
  const canReview = canEdit && hasPermission(user, "campaigns.manage");
  const sourceId = positiveId(params.get("source"));
  const drafts = useDraftHistoryInfiniteQuery(campaign.id, { refetchOnMountOrArgChange: true });
  const versions = [...new Map(drafts.currentData?.pages.flatMap(({ results }) =>
    results.map((draft) => [draft.id, draft] as const))).values()];
  const inHistory = versions.find(({ id }) => id === sourceId);
  const pinned = useStudioDraftQuery(sourceId && !inHistory ? { campaignId: campaign.id, draftId: sourceId } : skipToken);
  const source = sourceId ? inHistory ?? pinned.currentData ?? (pinned.isError ? versions[0] : undefined) : versions[0];
  const sources = source && !versions.some(({ id }) => id === source.id) ? [source, ...versions] : versions;
  const superseded = versions.some(({ parent_id }) => parent_id === source?.id);

  function pinSource(id: number) {
    selectStudioCopy({ source: id });
  }

  if (!source) {
    return (
      <div className={panelClass}>
        {drafts.isError ? (
          <InlineAlert tone="error" title={studio.historyError}>
            <Button variant="outline" size="sm" onClick={() => void drafts.refetch()}>{studio.retry}</Button>
          </InlineAlert>
        ) : drafts.isFetching || pinned.isFetching ? <p role="status">{studio.historyLoading}</p> : <p>{studio.noDrafts}</p>}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <section className={panelClass}>
        <label className="block max-w-xl text-sm font-semibold">
          {text.source}
          <select className={fieldClass} value={source.id} onChange={(event) => pinSource(Number(event.target.value))}>
            {sources.map((draft) => (
              <option key={draft.id} value={draft.id}>
                {draft.campaign_title} · {studio.version(draft.version)} · {formatDateTime(draft.created_at)}
              </option>
            ))}
          </select>
        </label>
        {drafts.hasNextPage && (
          <Button className="mt-3" size="sm" variant="outline" disabled={drafts.isFetching}
            onClick={() => void drafts.fetchNextPage()}>{drafts.isFetchingNextPage ? studio.loadingMore : studio.more}</Button>
        )}
        {drafts.isError && (
          <InlineAlert className="mt-3" tone="error" title={studio.historyError}>
            <Button variant="outline" size="sm" onClick={() => void drafts.refetch()}>{studio.retry}</Button>
          </InlineAlert>
        )}
        {superseded && <InlineAlert className="mt-3">{text.sourceStale}</InlineAlert>}
        {!canEdit && <p className={`mt-3 ${secondaryText}`}>{text.readOnly}</p>}
      </section>
      <SourceTranslations
        key={source.id}
        source={source}
        canEdit={canEdit && !superseded && !drafts.isError}
        canReview={canReview && !superseded && !drafts.isError}
        superseded={superseded}
        pinSource={() => pinSource(source.id)}
      />
    </div>
  );
}

function SourceTranslations({ source, canEdit, canReview, superseded, pinSource }: {
  source: GeneratedDraft; canEdit: boolean; canReview: boolean; superseded: boolean; pinSource: () => void;
}) {
  const params = useSearchParams();
  const ref = { campaignId: source.campaign_id, draftId: source.id };
  const history = useTranslationHistoryInfiniteQuery(ref, { refetchOnMountOrArgChange: true });
  const versions = [...new Map(history.currentData?.pages.flatMap(({ results }) =>
    results.map((record) => [record.id, record] as const))).values()];
  const [targets, setTargets] = useState<TranslationLanguage[]>([]);
  const selected = positiveId(params.get("translation"));
  const [saved, setSaved] = useState<CampaignTranslation | null>(null);
  const pinned = useStudioTranslationQuery(selected && history.currentData && saved?.id !== selected
    && !versions.some(({ id }) => id === selected) ? { ...ref, translationId: selected } : skipToken);
  const [jobId, setJobId] = useState(() => {
    const id = Number(params.get("job"));
    return Number.isSafeInteger(id) && id > 0 ? id : undefined;
  });
  const [failure, setFailure] = useState("");
  const [translate, { isLoading }] = useTranslateDraftMutation();
  const queryRef = { ...ref, ...(jobId && { jobId }) };
  const { currentData } = aiStudioApi.endpoints.translationJob.useQueryState(queryRef);
  const job = currentData?.job;
  const working = job?.status === "queued" || job?.status === "running";
  const progress = aiStudioApi.endpoints.translationJob.useQuery(queryRef, {
    pollingInterval: working || !currentData ? 3000 : 0,
    refetchOnMountOrArgChange: true,
  });
  const outcomes = job?.results ?? [];
  const failed = outcomes.filter((result) => result.status === "error");
  const successful = outcomes.filter((result) => result.status === "ok");
  const savedIds = successful.map(({ translation_id }) => translation_id).join(",");
  const refreshHistory = history.refetch;
  useEffect(() => {
    if (savedIds) void refreshHistory();
  }, [savedIds, refreshHistory]);
  const active = (history.isFetching && saved?.id === selected ? saved : undefined)
    ?? versions.find(({ id }) => id === selected)
    ?? (saved?.id === selected ? saved : null)
    ?? pinned.currentData
    ?? (!selected || pinned.isError ? versions[0] : undefined);

  function selectSaved(record: CampaignTranslation) {
    setSaved(record);
    selectStudioCopy({ source: source.id, translation: record.id }, undefined, source.campaign_id);
  }

  async function run(targetLanguages: TranslationLanguage[], retryFailed = false) {
    if (!canEdit || !targetLanguages.length || isLoading || working) return;
    setFailure("");
    pinSource();
    try {
      const submitted = await translate({ ...ref, targets: targetLanguages, retryFailed }).unwrap();
      const location = new URL(window.location.href);
      if (location.searchParams.get("source") === String(source.id)) {
        location.searchParams.set("job", String(submitted.id));
        window.history.replaceState(null, "", location);
      }
      setJobId(submitted.id);
    } catch (error) {
      if (jobId) {
        const location = new URL(window.location.href);
        if (location.searchParams.get("source") === String(source.id)) {
          location.searchParams.delete("job");
          window.history.replaceState(null, "", location);
        }
        setJobId(undefined);
      } else {
        void progress.refetch();
      }
      const issue = error as StudioApiError;
      setFailure(issue.status === 409 ? text.staleWrite :
        issue.status === 503 ? issue.message || text.busy :
        issue.status === 504 || issue.code === "timeout" ? text.timeout :
        !issue.status ? text.transport : issue.message || studio.unknownError);
    }
  }

  return (
    <>
      <section className={`${panelClass} space-y-4`}>
        <fieldset disabled={!canEdit || isLoading || working}>
          <legend className="text-sm font-semibold">{text.targets}</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {languages.map((language) => (
              <label key={language} className="flex items-center gap-2 rounded-lg border border-[#E3E1F1] px-3 py-2 text-sm has-checked:border-[#6D4FD3] has-checked:bg-[#F5F3FF] has-disabled:opacity-60">
                <input type="checkbox" className="accent-[#6D4FD3]" checked={targets.includes(language)}
                  aria-label={text.languages[language]}
                  onChange={(event) => setTargets(event.target.checked
                    ? [...targets, language] : targets.filter((target) => target !== language))} />
                <span>{text.languages[language]} <span className="text-[#5B607A]" lang={language}>{text.nativeNames[language]}</span></span>
              </label>
            ))}
          </div>
        </fieldset>
        <Button disabled={!canEdit || !targets.length || working} isLoading={isLoading}
          onClick={() => void run(targets)}>{isLoading ? text.translating : text.translate}</Button>
        {failure && <InlineAlert tone="error" title={text.translateError}>{failure}</InlineAlert>}
        {progress.isError && (
          <InlineAlert title={text.statusError}>
            <Button variant="outline" size="sm" onClick={() => void progress.refetch()}>{studio.retry}</Button>
          </InlineAlert>
        )}
        {job && (
          <div role="status" className={`space-y-2 ${secondaryText}`}>
            <p className="font-semibold">{text.jobStatus[job.status]}</p>
            {working && <p>{job.status === "queued" ? text.queueHelp : text.modelLoading}</p>}
            <ul className="flex flex-wrap gap-x-4 gap-y-1">
              {outcomes.map((result) => (
                <li key={result.language}>{text.languages[result.language]} · {text.stepStatus[result.status]}</li>
              ))}
            </ul>
            {successful.length > 0 && <p>{text.completed(successful.length)}</p>}
          </div>
        )}
        {failed.length > 0 && (
          <InlineAlert tone="error" title={text.failed}>
            <ul className="space-y-1">
              {failed.map(({ language, code }) => (
                <li key={language}><strong>{text.languages[language]}</strong> · {text.errors[code]}</li>
              ))}
            </ul>
            {job && !working && (
              <Button className="mt-2" size="sm" variant="outline" disabled={!canEdit || isLoading}
                onClick={() => void run(job.targets, true)}>{text.retryFailed}</Button>
            )}
          </InlineAlert>
        )}
      </section>

      <section className={`${panelClass} space-y-4`}>
        {history.isError && (
          <InlineAlert tone="error" title={text.loadError}>
            <Button variant="outline" size="sm" onClick={() => void history.refetch()}>{studio.retry}</Button>
          </InlineAlert>
        )}
        {history.isFetching && !history.currentData && <p role="status" className={secondaryText}>{text.loading}</p>}
        {active && (
          <div className="flex flex-wrap items-end gap-3">
            <label className="block w-full max-w-lg text-sm font-semibold">
              {text.versions}
              <select className={fieldClass} value={active.id}
                onChange={(event) => selectStudioCopy({ source: source.id, translation: Number(event.target.value) })}>
                {!versions.some(({ id }) => id === active.id) && (
                  <option value={active.id}>{text.versionOption(text.languages[active.language], active.version, text.reviewStatus[active.review_status])}</option>
                )}
                {versions.map((record) => (
                  <option key={record.id} value={record.id}>
                    {text.versionOption(text.languages[record.language], record.version, text.reviewStatus[record.review_status])} · {formatDateTime(record.created_at)}
                  </option>
                ))}
              </select>
            </label>
            <Button type="button" variant="outline" size="sm"
              onClick={() => selectStudioCopy({ source: source.id, translation: active.id, copy: active.id }, "quality")}>
              Open in Quality &amp; Review
            </Button>
            {history.hasNextPage && (
              <Button variant="outline" size="sm" disabled={history.isFetching} onClick={() => void history.fetchNextPage()}>
                {history.isFetchingNextPage ? studio.loadingMore : text.loadMore}
              </Button>
            )}
          </div>
        )}
        <TranslationComparison key={active?.id ?? "original"} source={source} translation={active}
          stale={superseded || !!active?.stale} canEdit={canEdit && !history.isFetching && !history.isError && !isLoading}
          canReview={canReview && !history.isFetching && !history.isError && !isLoading} onSaved={selectSaved} />
      </section>
    </>
  );
}
