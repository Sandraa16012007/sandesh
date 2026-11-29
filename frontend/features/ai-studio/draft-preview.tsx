"use client";

import { useState } from "react";

import { CopyIcon } from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { studioText as text } from "@/il8n/en/ai-studio";
import type { DraftRevision, GeneratedDraft } from "@/types/ai-studio";
import type { ChannelVariant } from "@/types/campaigns";
import { fieldClass } from "./styles";

const channelLimits: Partial<Record<ChannelVariant["channel"], number>> = { SMS: 160, PUSH: 100 };
const copyFields = (draft: GeneratedDraft) => ({
  campaign_title: draft.campaign_title,
  subject: draft.subject,
  content: draft.content,
});

export function DraftPreview({
  draft,
  editing,
  canEdit,
  isPrevious,
  pending,
  saving,
  onEdit,
  onDiscard,
  onSave,
}: {
  draft: GeneratedDraft;
  editing: boolean;
  canEdit: boolean;
  isPrevious: boolean;
  pending: boolean;
  saving: boolean;
  onEdit: () => void;
  onDiscard: () => void;
  onSave: (revision: DraftRevision) => void;
}) {
  const [channel, setChannel] = useState<"primary" | ChannelVariant["channel"]>("primary");
  const [copy, setCopy] = useState(() => copyFields(draft));
  const [variants, setVariants] = useState(draft.variants);
  const [feedback, setFeedback] = useState("");
  const [validation, setValidation] = useState("");
  const variant = (editing ? variants : draft.variants).find((item) => item.channel === channel);
  const subject = variant ? variant.subject ?? "" : editing ? copy.subject : draft.subject;
  const content = variant?.content ?? (editing ? copy.content : draft.content);
  const messageLength = !editing && variant ? variant.char_count : Array.from(content).length;

  async function copyToClipboard(value: string, label: string) {
    try {
      await navigator.clipboard.writeText(value);
      setFeedback(text.copied(label));
    } catch {
      setFeedback(text.copyFailed);
    }
  }

  function update(field: "subject" | "content", value: string) {
    setValidation("");
    if (channel === "primary") setCopy({ ...copy, [field]: value });
    else setVariants(variants.map((item) => item.channel === channel ? { ...item, [field]: value } : item));
  }

  function startEdit() {
    setCopy(copyFields(draft));
    setVariants(draft.variants);
    setValidation("");
    setFeedback("");
    onEdit();
  }

  function save() {
    if (!canEdit || pending) return;
    if (!copy.campaign_title.trim() || !copy.subject.trim() || !copy.content.trim()) {
      setValidation(text.missingCopy);
      return;
    }
    const revision: DraftRevision = {};
    for (const field of ["campaign_title", "subject", "content"] as const) {
      if (copy[field] !== draft[field]) revision[field] = copy[field];
    }
    if (variants.some((item, index) => item !== draft.variants[index])) {
      for (const item of variants) {
        const max = channelLimits[item.channel] ?? text.limits.body;
        if (!item.content.trim() || Array.from(item.content).length > max) {
          setValidation(text.invalidVariant(text.channels[item.channel], max));
          return;
        }
        if (item.channel === "EMAIL" && !item.subject?.trim()) {
          setValidation(text.emailSubject);
          return;
        }
      }
      revision.variants = variants.map(({ channel, subject, content }) => ({ channel, subject, content }));
    }
    if (!Object.keys(revision).length) {
      onDiscard();
      return;
    }
    setValidation("");
    onSave(revision);
  }

  return (
    <div className="mt-3 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="break-words text-lg font-semibold">{draft.campaign_title}</h3>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[#5B607A]">
            <Badge variant="neutral">{text.version(draft.version)}</Badge>
            <span>{text.operation[draft.operation]}</span>
            {draft.prompt_type && <span>{text.promptTypes[draft.prompt_type]}</span>}
            {draft.prompt_version && <span>{text.promptVersion(draft.prompt_version)}</span>}
            {isPrevious && <span>{text.previousVersion}</span>}
          </div>
        </div>
        {canEdit && !editing && (
          <Button variant="outline" size="sm" type="button" disabled={pending} onClick={startEdit}>{text.edit}</Button>
        )}
      </div>

      <label className="block text-sm font-semibold sm:max-w-xs">
        {text.displayChannel}
        <select
          className={fieldClass}
          value={channel}
          onChange={(event) => { setChannel(event.target.value as typeof channel); setFeedback(""); }}
        >
          <option value="primary">{text.primary}</option>
          {draft.variants.map((item) => <option key={item.channel} value={item.channel}>{text.channels[item.channel]}</option>)}
        </select>
      </label>

      {editing ? (
        <form onSubmit={(event) => { event.preventDefault(); save(); }} className="space-y-4">
          {channel === "primary" && (
            <label className="block text-sm font-semibold">
              {text.titleField}
              <input className={fieldClass} value={copy.campaign_title} onChange={(event) => setCopy({ ...copy, campaign_title: event.target.value })} maxLength={text.limits.subject} disabled={saving} />
            </label>
          )}
          <label className="block text-sm font-semibold">
            {text.subject}
            <input className={fieldClass} value={subject} onChange={(event) => update("subject", event.target.value)} maxLength={text.limits.subject} disabled={saving} />
          </label>
          <label className="block text-sm font-semibold">
            {text.body}
            <textarea className={`${fieldClass} min-h-36 resize-y`} value={content} onChange={(event) => update("content", event.target.value)} maxLength={text.limits.body} disabled={saving} />
          </label>
          <p className="text-xs text-[#5B607A]">
            {text.characters(messageLength)}{variant && channelLimits[variant.channel] ? ` / ${channelLimits[variant.channel]}` : ""}
          </p>
          {validation && <InlineAlert tone="error">{validation}</InlineAlert>}
          <p className="text-sm text-[#5B607A]">{text.revisionHelp}</p>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" isLoading={saving} disabled={!canEdit}>{saving ? text.saving : text.save}</Button>
            <Button type="button" variant="outline" disabled={saving} onClick={onDiscard}>{text.cancel}</Button>
          </div>
        </form>
      ) : (
        <>
          <div className="rounded-lg border border-[#E3E1F1]">
            <div className="space-y-1 border-b border-[#E3E1F1] p-3.5 sm:p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold">{text.subject}</h4>
                {subject && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => void copyToClipboard(subject, text.subject)}>
                    <CopyIcon size={14} />{text.copySubject}
                  </Button>
                )}
              </div>
              <p className="break-words text-sm text-[#0F1222]">{subject || text.noSubject}</p>
            </div>
            <div className="space-y-2 p-3.5 sm:p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold">{text.body}</h4>
                <Button type="button" variant="ghost" size="sm" onClick={() => void copyToClipboard(content, text.body)}>
                  <CopyIcon size={14} />{text.copyMessage}
                </Button>
              </div>
              <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-[#0F1222]">{content}</p>
              <p className="text-xs text-[#5B607A]">{text.characters(messageLength)}</p>
            </div>
          </div>
          {feedback && <p className="text-sm text-[#5B607A]" role="status">{feedback}</p>}
          {draft.placeholders.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-xs text-[#5B607A]">
              <span className="mr-1 font-semibold">{text.placeholders}</span>
              {draft.placeholders.map((item) => (
                <span key={item} className="max-w-full break-all rounded-md border border-[#E3E1F1] bg-[#F4F3FB] px-1.5 py-0.5 font-mono">{`{{${item}}}`}</span>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
