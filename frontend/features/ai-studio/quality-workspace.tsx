"use client";

import { skipToken } from "@reduxjs/toolkit/query";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  useCheckContentQualityMutation, useContentReviewsInfiniteQuery, useDecideContentReviewMutation,
  useMatchingReviewedTemplatesInfiniteQuery, usePublishReviewedTemplateMutation, useReviewAuditInfiniteQuery,
  useReviewCandidateQuery, useReviewCandidatesInfiniteQuery, type StudioApiError,
} from "@/api/ai-studio";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { getCampaignActions } from "@/features/campaigns/actions";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { formatDateTime } from "@/features/users/utils";
import { studioText } from "@/il8n/en/ai-studio";
import { hasPermission } from "@/lib/permissions";
import { useAppSelector } from "@/lib/store";
import type { ContentReview, ContentReviewEvent, QualitySeverity, ReviewCandidate, StudioPage } from "@/types/ai-studio";
import type { Campaign } from "@/types/campaigns";
import type { ChannelHint } from "@/types/templates";
import { selectStudioCopy, studioHref } from "./location";
import { fieldClass, panelClass } from "./styles";

const muted = "text-sm text-[#5B607A]";
const label = "block text-sm font-semibold text-[#0F1222]";
const linkClass = "font-semibold text-[#6D4FD3] hover:underline";
const severityStyle = { PASS: "success", WARNING: "warning", BLOCKED: "danger" } as const;
const reviewStyle = { CHECKED: "neutral", PENDING_REVIEW: "in-review", APPROVED: "approved", CHANGES_REQUESTED: "action-needed" } as const;
const reviewLabel = { CHECKED: "Checked", PENDING_REVIEW: "Pending review", APPROVED: "Content approved", CHANGES_REQUESTED: "Changes requested" };
const kinds = { DRAFT: "Draft", TRANSLATION: "Translation", PERSONALIZATION: "Personalization", OPTIMIZATION: "Optimization" };
const eventLabels: Record<ContentReviewEvent["action"], string> = {
  "content.quality_check": "Quality checked",
  "content.review_submit": "Submitted for review",
  "content.review_approve": "Content approved",
  "content.review_reject": "Changes requested",
  "content.review_template_link": "Template linked",
};
const channelLabels: Record<ChannelHint, string> = { ANY: "Primary copy", EMAIL: "Email", SMS: "SMS", WHATSAPP: "WhatsApp" };

function rows<T extends { id: number }>(pages?: StudioPage<T>[]) {
  return [...new Map(pages?.flatMap(({ results }) => results.map((item) => [item.id, item] as const))).values()];
}

function message(error: unknown, fallback: string) {
  return (error as StudioApiError | undefined)?.message || fallback;
}

function More({ loading, load }: { loading: boolean; load: () => void }) {
  return <Button size="sm" type="button" variant="outline" disabled={loading} onClick={load}>
    {loading ? studioText.loadingMore : studioText.more}
  </Button>;
}

export function QualityWorkspace({ campaign, copyId }: { campaign: Campaign; copyId: number | null }) {
  const candidates = useReviewCandidatesInfiniteQuery(campaign.id, { refetchOnMountOrArgChange: true });
  const copies = rows(candidates.currentData?.pages);
  const pin = useReviewCandidateQuery(copyId && !copies.some(({ id }) => id === copyId)
    ? { campaignId: campaign.id, draftId: copyId } : skipToken, { refetchOnMountOrArgChange: true });
  const selected = copyId ? copies.find(({ id }) => id === copyId) ?? pin.currentData
    : copies.find(({ stale }) => !stale) ?? copies[0];
  const options = pin.currentData ? [pin.currentData, ...copies] : copies;

  return (
    <div className="space-y-4">
      <section className={panelClass}>
        <h2 className="font-semibold">Quality &amp; Review</h2>
        <p className={`${muted} mt-1`}>Screen and review the exact version before using it in a campaign template.</p>
        {(options.length > 0 || pin.isError) && <label className={`${label} mt-4 max-w-2xl`}>
          Saved copy
          <select className={fieldClass} value={selected?.id ?? ""} onChange={(event) => selectStudioCopy({ copy: Number(event.target.value) })}>
            {!selected && <option value="">Choose saved copy</option>}
            {options.map((copy) => <option key={copy.id} value={copy.id}>
              {kinds[copy.kind]} · {copy.language.toUpperCase()} · v{copy.version} · {copy.campaign_title}{copy.stale ? " · Superseded" : ""}
            </option>)}
          </select>
        </label>}
        {candidates.hasNextPage && <div className="mt-3">
          <More loading={candidates.isFetching} load={() => void candidates.fetchNextPage()} />
        </div>}
        {candidates.isError && <InlineAlert className="mt-3" tone="error" title="Could not load saved copy">
          <Button type="button" variant="outline" size="sm" onClick={() => void candidates.refetch()}>{studioText.retry}</Button>
        </InlineAlert>}
        {pin.isError && <InlineAlert className="mt-3" tone="error" title="Selected copy could not be loaded">
          {message(pin.error, "Choose another saved version.")}
        </InlineAlert>}
        {!selected && !pin.isError && !candidates.isError && <p className={`${muted} mt-3`} role="status">
          {candidates.isFetching || pin.isFetching ? studioText.historyLoading : studioText.noDrafts}
        </p>}
      </section>
      {selected && <ReviewVersion key={selected.id} campaign={campaign} copy={selected} />}
    </div>
  );
}

function ReviewVersion({ campaign, copy }: { campaign: Campaign; copy: ReviewCandidate }) {
  const user = useAppSelector((state) => state.auth.user);
  const { canEdit } = getCampaignActions(campaign, user);
  const canManage = canEdit && hasPermission(user, "campaigns.manage");
  const canCreate = hasPermission(user, "templates.write");
  const ref = { campaignId: campaign.id, draftId: copy.id };
  const reviews = useContentReviewsInfiniteQuery(ref, { refetchOnMountOrArgChange: true });
  const history = rows(reviews.currentData?.pages);
  const current = history.find(({ stale }) => !stale);
  const [check, checking] = useCheckContentQualityMutation();
  const [decide, deciding] = useDecideContentReviewMutation();
  const [feedback, setFeedback] = useState<{ error: boolean; text: string }>();
  const busy = checking.isLoading || deciding.isLoading || reviews.isFetching;
  const usable = canEdit && !copy.stale && !reviews.isError;
  const needsTranslation = copy.translation_review_status !== null && copy.translation_review_status !== "approved";
  const rejected = history.some(({ status }) => status === "CHANGES_REQUESTED");
  const linked = campaign.linked_templates?.find(({ language }) => language === copy.language);

  async function runCheck() {
    setFeedback(undefined);
    try {
      await check(ref).unwrap();
      setFeedback({ error: false, text: "Quality report saved." });
    } catch (error) {
      setFeedback({ error: true, text: message(error, "Could not screen this version.") });
    }
  }

  async function saveDecision(action: "submit" | "approve" | "reject", comment: string) {
    if (!current) return;
    setFeedback(undefined);
    try {
      const result = await decide({ ...ref, reviewId: current.id, action, comment }).unwrap();
      setFeedback({ error: false, text: reviewLabel[result.status] });
    } catch (error) {
      setFeedback({ error: true, text: message(error, "Could not save the review decision.") });
    }
  }

  return (
    <>
      <div className="grid items-start gap-4 xl:grid-cols-2">
        <section className={`${panelClass} min-w-0 space-y-3`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold">Copy under review</h3>
            <Badge variant={copy.stale ? "warning" : "purple"}>{copy.stale ? "Superseded" : `v${copy.version} · ${copy.language.toUpperCase()}`}</Badge>
          </div>
          <div lang={copy.language} dir="auto" className="space-y-2 break-words text-sm">
            <p className="font-semibold">{copy.subject}</p>
            <p className="whitespace-pre-wrap">{copy.content}</p>
          </div>
          {copy.variants.length > 0 && <details className="border-t border-[#E3E1F1] pt-3 text-sm">
            <summary className="cursor-pointer font-semibold">Channel variants</summary>
            <ul className="mt-3 space-y-3">
              {copy.variants.map((variant) => (
                <li key={variant.channel} className="rounded-lg border border-[#E3E1F1] p-3">
                  <p className="text-xs font-semibold text-[#5B607A]">{variant.channel}</p>
                  <div lang={copy.language} dir="auto" className="mt-1 whitespace-pre-wrap break-words">
                    {variant.subject && <p className="font-semibold">{variant.subject}</p>}
                    <p>{variant.content}</p>
                  </div>
                </li>
              ))}
            </ul>
          </details>}
        </section>
        <section className={`${panelClass} min-w-0 space-y-3`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold">Quality report</h3>
            {usable && <Button size="sm" type="button" variant="outline" disabled={busy} isLoading={checking.isLoading}
              onClick={() => void runCheck()}>Run quality check</Button>}
          </div>
          {feedback && <InlineAlert tone={feedback.error ? "error" : "success"}>{feedback.text}</InlineAlert>}
          {reviews.isError && <InlineAlert tone="error" title="Could not load review reports">
            <Button size="sm" type="button" variant="outline" onClick={() => void reviews.refetch()}>{studioText.retry}</Button>
          </InlineAlert>}
          {copy.stale && <p className={muted}>Choose a current version to run screening and submit for review.</p>}
          {!current && !reviews.isError && <p className={muted} role="status">
            {reviews.isFetching ? "Loading review reports…" : "This version needs a current quality report."}
          </p>}
          {current && <Report review={current} />}
          {current && usable && !rejected && current.status === "CHECKED" && current.report.status !== "BLOCKED" &&
            <Decision key={`${current.id}:submit`} mode="submit" busy={busy} save={saveDecision} />}
          {current?.status === "PENDING_REVIEW" && usable && canManage &&
            <Decision key={`${current.id}:review`} mode="review" busy={busy} save={saveDecision} />}
          {current?.status === "PENDING_REVIEW" && !canManage && <p className={muted}>Waiting for a campaign manager to decide.</p>}
          {rejected && <p className={muted}>Save a new revision to address the reviewer’s comments.</p>}
          {history.filter(({ stale }) => stale).map((report) => (
            <details key={report.id} className="border-t border-[#E3E1F1] pt-3 text-sm">
              <summary className="cursor-pointer font-semibold">Previous report · {formatDateTime(report.checked_at)}</summary>
              <div className="mt-3"><Report review={report} /></div>
            </details>
          ))}
          {reviews.hasNextPage && <More loading={reviews.isFetching} load={() => void reviews.fetchNextPage()} />}
        </section>
      </div>
      {current?.status === "APPROVED" && !current.stale && !copy.stale && (
        <section className={`${panelClass} space-y-3`}>
          <h3 className="font-semibold">Publish to campaign templates</h3>
          {linked ? <p className={muted}>
            {linked.content_review_id === current.id ? `${linked.template_name} is linked to this campaign.`
              : `This campaign already has a ${linked.language_name} template. Unlink it on the campaign before using a different review.`}{" "}
            <Link className={linkClass} href={`/campaigns/${campaign.id}?tab=templates`}>Open campaign templates</Link>
          </p> : needsTranslation ? <p className={muted}>
            Accept this version in the Translations tab before publishing.{" "}
            <Link className={linkClass} href={studioHref(campaign.id, "translations", {
              source: copy.translation_source_id, translation: copy.translation_id, copy: copy.id,
            })}>Open Translations</Link>
          </p> : canManage && usable ? (
            <PublishForm key={current.id} campaignId={campaign.id} copy={copy} reviewId={current.id} canCreate={canCreate} />
          ) : <p className={muted}>{campaign.status === "DRAFT" ? "A campaign manager can link this copy." : "Templates can be linked on draft campaigns."}</p>}
        </section>
      )}
      <AuditHistory campaignId={campaign.id} copyId={copy.id} />
    </>
  );
}

function Severity({ value }: { value: QualitySeverity }) {
  return <Badge variant={severityStyle[value]} size="sm">{value}</Badge>;
}

function Report({ review }: { review: ContentReview }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Severity value={review.report.status} />
        <Badge variant={reviewStyle[review.status]} size="sm">{reviewLabel[review.status]}</Badge>
        {review.stale && <Badge variant="warning" size="sm">Stale report</Badge>}
        <time className="text-xs text-[#5B607A]" dateTime={review.checked_at}>{formatDateTime(review.checked_at)}</time>
      </div>
      <ul className="space-y-2">
        {review.report.findings.map((finding, index) => (
          <li key={`${finding.field}:${finding.code}:${index}`} className="rounded-lg border border-[#E3E1F1] p-3 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <Severity value={finding.status} />
              <span className="text-xs font-semibold text-[#5B607A]">{finding.field.replaceAll(".", " · ").replaceAll("_", " ")}</span>
            </div>
            <p className="mt-2 font-medium">{finding.reason}</p>
            <p className={`${muted} mt-1`}>{finding.recommendation}</p>
          </li>
        ))}
      </ul>
      {review.submission_comment && <div className="text-sm">
        <p className="font-semibold">Submission comment</p>
        <p className="whitespace-pre-wrap break-words" dir="auto">{review.submission_comment}</p>
      </div>}
      {review.reviewer_comment && <div className="text-sm">
        <p className="font-semibold">Reviewer comment</p>
        <p className="whitespace-pre-wrap break-words" dir="auto">{review.reviewer_comment}</p>
      </div>}
    </div>
  );
}

function Decision({ mode, busy, save }: {
  mode: "submit" | "review"; busy: boolean;
  save: (action: "submit" | "approve" | "reject", comment: string) => Promise<void>;
}) {
  const [comment, setComment] = useState("");
  return <div className="space-y-3 border-t border-[#E3E1F1] pt-3">
    <label className={label}>
      {mode === "submit" ? "Submission comment (optional)" : "Reviewer comment (required to request changes)"}
      <textarea className={`${fieldClass} min-h-20 resize-y`} maxLength={2000} value={comment}
        onChange={(event) => setComment(event.target.value)} disabled={busy} />
    </label>
    {mode === "submit" ? (
      <Button type="button" size="sm" disabled={busy} onClick={() => void save("submit", comment.trim())}>Submit for review</Button>
    ) : <div className="flex flex-wrap gap-2">
      <Button type="button" size="sm" disabled={busy} onClick={() => void save("approve", comment.trim())}>Approve content</Button>
      <Button type="button" size="sm" variant="outline" disabled={busy || !comment.trim()}
        onClick={() => void save("reject", comment.trim())}>Request changes</Button>
    </div>}
  </div>;
}

function PublishForm({ campaignId, copy, reviewId, canCreate }: {
  campaignId: number; copy: ReviewCandidate; reviewId: number; canCreate: boolean;
}) {
  const [mode, setMode] = useState<"create" | "existing">(canCreate ? "create" : "existing");
  const [channel, setChannel] = useState<ChannelHint>("ANY");
  const [name, setName] = useState("");
  const [templateId, setTemplateId] = useState("");
  const [makeDefault, setMakeDefault] = useState(false);
  const [failure, setFailure] = useState("");
  const ref = { campaignId, draftId: copy.id, reviewId };
  const [publish, publishing] = usePublishReviewedTemplateMutation();
  const templates = useMatchingReviewedTemplatesInfiniteQuery(mode === "existing" ? { ...ref, channel } : skipToken,
    { refetchOnMountOrArgChange: true });
  const matches = rows(templates.currentData?.pages);
  const matching = matches.some(({ id }) => String(id) === templateId);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (mode === "create" ? !name.trim() : !matching) return;
    setFailure("");
    try {
      await publish({
        ...ref, payload: { ...(mode === "create" ? { name: name.trim() } : { template_id: Number(templateId) }),
          channel_hint: channel, is_default: makeDefault },
      }).unwrap();
    } catch (error) {
      setFailure(message(error, "Could not link the template."));
    }
  }

  return <form onSubmit={submit} className="space-y-3">
    <p className={muted}>Link this approved copy. Submit and approve the campaign separately from its campaign page.</p>
    <div className="grid gap-3 sm:grid-cols-2">
      {canCreate && <label className={label}>Template action
        <select className={fieldClass} value={mode} onChange={(event) => setMode(event.target.value === "create" ? "create" : "existing")}>
          <option value="create">Create new template</option><option value="existing">Link matching template</option>
        </select>
      </label>}
      <label className={label}>Template channel
        <select className={fieldClass} value={channel} onChange={(event) => { setTemplateId(""); setChannel(event.target.value as ChannelHint); }}>
          {(Object.keys(channelLabels) as ChannelHint[]).filter((item) => item === "ANY" || copy.variants.some(({ channel }) => channel === item))
            .map((item) => <option key={item} value={item}>{channelLabels[item]}</option>)}
        </select>
      </label>
      {mode === "create" ? <label className={label}>Template name
        <input className={fieldClass} value={name} onChange={(event) => setName(event.target.value)} maxLength={200} required />
      </label> : <label className={label}>Matching template
        <select className={fieldClass} value={matching ? templateId : ""} onChange={(event) => setTemplateId(event.target.value)} required>
          <option value="">{templates.isFetching ? "Loading templates…" : "Choose a template"}</option>
          {matches.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>}
    </div>
    {mode === "existing" && templates.isError && <InlineAlert tone="error">
      {message(templates.error, "Could not find matching templates.")}
    </InlineAlert>}
    {mode === "existing" && !matches.length && !templates.isFetching && !templates.isError &&
      <p className={muted}>No active template matches this language, channel and reviewed copy.</p>}
    {templates.hasNextPage && <More loading={templates.isFetching} load={() => void templates.fetchNextPage()} />}
    {failure && <InlineAlert tone="error">{failure}</InlineAlert>}
    <label className={`${muted} flex items-center gap-2`}>
      <input type="checkbox" checked={makeDefault} onChange={(event) => setMakeDefault(event.target.checked)} />
      Set as the campaign’s default template
    </label>
    <Button type="submit" size="sm" isLoading={publishing.isLoading} disabled={mode === "create" ? !name.trim() : !matching}>
      {mode === "create" ? "Create and link template" : "Link template"}
    </Button>
  </form>;
}

function AuditHistory({ campaignId, copyId }: { campaignId: number; copyId: number }) {
  const audit = useReviewAuditInfiniteQuery({ campaignId, draftId: copyId }, { refetchOnMountOrArgChange: true });
  const events = rows(audit.currentData?.pages);
  return <section className={`${panelClass} space-y-3`}>
    <h3 className="font-semibold">Review audit history</h3>
    {audit.isError ? <InlineAlert tone="error" title="Could not load review history">
      <Button size="sm" type="button" variant="outline" onClick={() => void audit.refetch()}>{studioText.retry}</Button>
    </InlineAlert> : !events.length ? <p className={muted} role="status">
      {audit.isFetching ? "Loading review history…" : "No review events for this version yet."}
    </p> : <ol className="divide-y divide-[#E3E1F1] text-sm">
      {events.map((event) => <li key={event.id} className="flex flex-wrap justify-between gap-2 py-2">
        <div>
          <span className="font-medium">{eventLabels[event.action]}</span>
          <span className={`ml-2 ${muted}`}>Review #{event.review_id}{event.actor_id ? ` · User #${event.actor_id}` : ""}</span>
          {event.template_id && <Link className={`ml-2 ${linkClass}`} href={`/campaigns/${campaignId}?tab=templates`}>Open campaign templates</Link>}
        </div>
        <time className={muted} dateTime={event.created_at}>{formatDateTime(event.created_at)}</time>
      </li>)}
    </ol>}
    {audit.hasNextPage && <More loading={audit.isFetching} load={() => void audit.fetchNextPage()} />}
  </section>;
}
