"use client";

import { useState } from "react";

import { useReviewTranslationMutation, useReviseTranslationMutation, type StudioApiError } from "@/api/ai-studio";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { formatDateTime } from "@/features/users/utils";
import { studioText as studio, translationText as text } from "@/il8n/en/ai-studio";
import type { CampaignTranslation, GeneratedDraft, TranslationReview, TranslationRevision } from "@/types/ai-studio";
import type { ChannelVariant } from "@/types/campaigns";
import { fieldClass } from "./styles";

const statusVariant = { pending: "pending", approved: "approved", rejected: "action-needed" };
const comparisonCard = "min-w-0 space-y-3 rounded-xl border border-[#E3E1F1] p-4";
const longCopy = "whitespace-pre-wrap break-words text-sm leading-relaxed text-[#0F1222]";
const labelClass = "mb-1 text-xs font-semibold text-[#5B607A]";

function CopyFields({ subject, content }: { subject?: string | null; content: string }) {
  return (
    <dl className="space-y-3">
      <div>
        <dt className={labelClass}>{studio.subject}</dt>
        <dd className={longCopy} dir="auto">{subject || studio.noSubject}</dd>
      </div>
      <div>
        <dt className={labelClass}>{studio.body}</dt>
        <dd className={longCopy} dir="auto">{content}</dd>
      </div>
    </dl>
  );
}

export function TranslationComparison({ source, translation, stale, canEdit, canReview, onSaved }: {
  source: GeneratedDraft;
  translation?: CampaignTranslation;
  stale: boolean;
  canEdit: boolean;
  canReview: boolean;
  onSaved: (record: CampaignTranslation) => void;
}) {
  const [channel, setChannel] = useState<ChannelVariant["channel"] | "primary">("primary");
  const [edits, setEdits] = useState<{ subject: string; content: string } | null>(null);
  const [notes, setNotes] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [save, saving] = useReviseTranslationMutation();
  const [review, reviewing] = useReviewTranslationMutation();
  const pending = saving.isLoading || reviewing.isLoading;
  const original = source.variants.find((row) => row.channel === channel) ?? source;
  const copy = translation?.variants.find((row) => row.channel === channel) ?? translation;
  const current = !!translation?.is_latest && !stale;
  const reviewNotes = notes ?? translation?.review_notes ?? "";

  function requestError(failure: unknown) {
    const issue = failure as StudioApiError;
    setError(issue.status === 409 ? text.staleWrite
      : Object.values(issue.details ?? {}).flat()[0] || issue.message || studio.unknownError);
  }

  async function saveRevision() {
    if (!translation || !copy || !edits || !current || !canEdit || pending) return;
    const revision: TranslationRevision = {};
    if (edits.subject !== (copy.subject ?? "")) revision.subject = edits.subject;
    if (edits.content !== copy.content) revision.content = edits.content;
    if (!Object.keys(revision).length) return;
    if (Object.values(revision).some((value) => !value.trim())) {
      setError(studio.missingCopy);
      return;
    }
    if (channel !== "primary") revision.channel = channel;
    setError("");
    setMessage("");
    try {
      const record = await save({
        campaignId: source.campaign_id, draftId: source.id, translationId: translation.id, revision,
      }).unwrap();
      setEdits(null);
      onSaved(record);
    } catch (failure) {
      requestError(failure);
    }
  }

  async function setDecision(status: TranslationReview["review_status"]) {
    if (!translation || !current || !canReview || edits || pending) return;
    setError("");
    setMessage("");
    try {
      const record = await review({
        campaignId: source.campaign_id, draftId: source.id, translationId: translation.id,
        review: { review_status: status, review_notes: reviewNotes },
      }).unwrap();
      setNotes(null);
      setMessage(text.reviewSaved);
      onSaved(record);
    } catch (failure) {
      requestError(failure);
    }
  }

  return (
    <div className="space-y-4">
      <label className="block max-w-xs text-sm font-semibold">
        {studio.displayChannel}
        <select className={fieldClass} value={channel} disabled={!!edits || pending}
          onChange={(event) => setChannel(event.target.value as typeof channel)}>
          <option value="primary">{studio.primary}</option>
          {source.variants.map(({ channel }) => <option key={channel} value={channel}>{studio.channels[channel]}</option>)}
        </select>
      </label>
      {translation && stale && <InlineAlert title={text.stale}>{text.staleHelp}</InlineAlert>}
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <section className={`${comparisonCard} bg-[#FAF9FE]`} lang="en">
          <h3 className="font-semibold">{text.original} · {text.languages.en}</h3>
          <Badge variant="neutral">{text.sourceVersion(source.version)}</Badge>
          <CopyFields subject={original.subject} content={original.content} />
        </section>
        <section className={comparisonCard}>
          <h3 className="font-semibold">{text.translated}{translation && ` · ${text.languages[translation.language]}`}</h3>
          {translation && copy ? (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={statusVariant[translation.review_status]}>{text.reviewStatus[translation.review_status]}</Badge>
                <Badge variant="neutral">{text.version(translation.version)}</Badge>
                <Badge variant="neutral">{text.sourceVersion(translation.source_version)}</Badge>
                {!translation.is_latest && <span className="text-xs text-[#5B607A]">{text.older}</span>}
              </div>
              {edits ? (
                <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); void saveRevision(); }}>
                  {original.subject && (
                    <label className="block text-sm font-semibold">
                      {studio.subject}
                      <input className={fieldClass} value={edits.subject} maxLength={text.limits.subject}
                        disabled={pending} lang={translation.language} dir="auto"
                        onChange={(event) => setEdits({ ...edits, subject: event.target.value })} />
                    </label>
                  )}
                  <label className="block text-sm font-semibold">
                    {studio.body}
                    <textarea className={`${fieldClass} min-h-36 resize-y leading-relaxed`} value={edits.content}
                      maxLength={text.limits.content} disabled={pending} lang={translation.language} dir="auto"
                      onChange={(event) => setEdits({ ...edits, content: event.target.value })} />
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <Button type="submit" isLoading={saving.isLoading}
                      disabled={!canEdit || !current || (edits.subject === (copy.subject ?? "") && edits.content === copy.content)}>
                      {studio.save}
                    </Button>
                    <Button type="button" variant="outline" disabled={pending}
                      onClick={() => { setEdits(null); setError(""); }}>{studio.cancel}</Button>
                  </div>
                </form>
              ) : (
                <>
                  <div lang={translation.language}><CopyFields subject={copy.subject} content={copy.content} /></div>
                  {current && canEdit && (
                    <Button variant="outline" size="sm" disabled={pending}
                      onClick={() => { setEdits({ subject: copy.subject ?? "", content: copy.content }); setMessage(""); setError(""); }}>
                      {text.edit}
                    </Button>
                  )}
                </>
              )}
              <p className="break-words text-xs text-[#5B607A]">
                {translation.provider === "mock" ? text.mock : text.model(translation.model)}
              </p>
            </>
          ) : <p className="text-sm text-[#5B607A]">{text.previewEmpty}</p>}
        </section>
      </div>
      {translation && (
        <section className={`${comparisonCard} bg-[#FAF9FE]`}>
          <h3 className="font-semibold">{text.reviewerNotes}</h3>
          {translation.reviewed_at && <p className="text-xs text-[#5B607A]">{text.reviewed(formatDateTime(translation.reviewed_at))}</p>}
          {current && canReview && !edits ? (
            <>
              <label className="block text-sm">
                {text.optionalNotes}
                <textarea className={`${fieldClass} min-h-24 resize-y`} value={reviewNotes}
                  maxLength={text.limits.notes} disabled={pending} dir="auto"
                  onChange={(event) => setNotes(event.target.value)} />
              </label>
              <div className="flex flex-wrap gap-2">
                <Button disabled={pending} onClick={() => void setDecision("approved")}>{text.accept}</Button>
                <Button variant="outline" disabled={pending} onClick={() => void setDecision("rejected")}>{text.requestChanges}</Button>
              </div>
            </>
          ) : translation.review_notes && <p className={longCopy} dir="auto">{translation.review_notes}</p>}
        </section>
      )}
      {message && <InlineAlert tone="success">{message}</InlineAlert>}
      {error && <InlineAlert tone="error" title={text.saveError}>{error}</InlineAlert>}
    </div>
  );
}
