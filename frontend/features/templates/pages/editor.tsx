"use client";

import React, { useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { AuthGate } from "@/components/auth/AuthGate";
import { Can } from "@/components/auth";
import { AppShell } from "@/components/layout/app-shell";
import {
  AlertTriangleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  InfoIcon,
  LoaderIcon,
} from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAppSelector } from "@/lib/store";
import { hasPermission } from "@/lib/permissions";
import { parseApiError } from "@/lib/api-error";
import { useTemplate } from "@/features/templates/hooks";
import {
  activateTemplateApi,
  createTemplateApi,
  deactivateTemplateApi,
  duplicateTemplateApi,
  updateTemplateApi,
} from "@/api/templates";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import {
  AVAILABLE_PLACEHOLDERS,
  CHANNEL_HINTS,
  INDIAN_LANGUAGES,
  SAMPLE_PREVIEW_DATA,
  TEMPLATE_CATEGORIES,
} from "@/features/templates/constants";
import type { ChannelHint, TemplateCategory } from "@/types/templates";

const PLACEHOLDER_RE = /\{\{\s*(\w+)\s*\}\}/g;
const VALID_SET = new Set(AVAILABLE_PLACEHOLDERS.map((p) => p.name));

function renderPreviewText(text: string, values: Record<string, string>): { rendered: string; missing: string[]; unknown: string[] } {
  if (!text) return { rendered: "", missing: [], unknown: [] };
  const missing: string[] = [];
  const unknown: string[] = [];

  const rendered = text.replace(PLACEHOLDER_RE, (_, name) => {
    if (!VALID_SET.has(name)) {
      if (!unknown.includes(name)) unknown.push(name);
      return `{{${name}}}`;
    }
    const val = values[name];
    if (val === undefined || val === null || val === "") {
      if (!missing.includes(name)) missing.push(name);
      return "";
    }
    return val;
  });

  return { rendered, missing, unknown };
}

function calculateSmsSegments(content: string): { count: number; isUnicode: boolean } {
  if (!content) return { count: 0, isUnicode: false };
  // Check if contains non-ASCII characters
  const isUnicode = /[^\u0000-\u007F]/.test(content);
  const segmentLimit = isUnicode ? 70 : 160;
  const count = Math.ceil(content.length / segmentLimit) || 1;
  return { count, isUnicode };
}

export default function TemplateEditorPage({ mode = "create" }: { mode?: "create" | "edit" }) {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const templateId = params?.id ? Number(params.id) : null;

  const user = useAppSelector((state) => state.auth.user);
  const canWrite = hasPermission(user, "templates.write");
  const canManage = hasPermission(user, "templates.manage");

  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const {
    template,
    isLoading,
    error: loadError,
    refresh: refreshTemplate,
  } = useTemplate(mode === "edit" ? templateId : null);

  // Form fields
  const [name, setName] = useState("");
  const [category, setCategory] = useState<TemplateCategory>("PUBLIC_AWARENESS");
  const [language, setLanguage] = useState("hi");
  const [channelHint, setChannelHint] = useState<ChannelHint>("ANY");
  const [subject, setSubject] = useState("");
  const [content, setContent] = useState("");
  const [isActive, setIsActive] = useState(true);

  const [showPlaceholders, setShowPlaceholders] = useState(true);
  const [confirmDialog, setConfirmDialog] = useState<"deactivate" | "activate" | "duplicate" | null>(null);

  const contentTextareaRef = useRef<HTMLTextAreaElement>(null);

  // Initialize fields when template is loaded
  const [initializedId, setInitializedId] = useState<number | null>(null);
  if (template && initializedId !== template.id) {
    setInitializedId(template.id);
    setName(template.name);
    setCategory(template.category);
    setLanguage(template.language);
    setChannelHint(template.channel_hint);
    setSubject(template.subject || "");
    setContent(template.content);
    setIsActive(template.is_active);
  }

  // Insert placeholder at cursor in textarea
  const insertPlaceholder = (placeholderName: string) => {
    const textarea = contentTextareaRef.current;
    const tag = `{{${placeholderName}}}`;
    if (!textarea) {
      setContent((prev) => prev + tag);
      return;
    }

    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const nextContent = content.substring(0, start) + tag + content.substring(end);
    setContent(nextContent);

    // Reset cursor after inserted tag
    setTimeout(() => {
      textarea.focus();
      textarea.setSelectionRange(start + tag.length, start + tag.length);
    }, 0);
  };

  // Preview computations
  const previewSubject = useMemo(
    () => renderPreviewText(subject, SAMPLE_PREVIEW_DATA),
    [subject]
  );
  const previewContent = useMemo(
    () => renderPreviewText(content, SAMPLE_PREVIEW_DATA),
    [content]
  );

  const missingValues = useMemo(
    () => Array.from(new Set([...previewSubject.missing, ...previewContent.missing])),
    [previewSubject.missing, previewContent.missing]
  );

  const unknownPlaceholders = useMemo(
    () => Array.from(new Set([...previewSubject.unknown, ...previewContent.unknown])),
    [previewSubject.unknown, previewContent.unknown]
  );

  const smsSegments = useMemo(
    () => calculateSmsSegments(content),
    [content]
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    setSuccessMessage(null);

    if (!name.trim()) {
      setSaveError("Template name is required.");
      return;
    }
    if (!content.trim()) {
      setSaveError("Template content is required.");
      return;
    }
    if (channelHint === "EMAIL" && !subject.trim()) {
      setSaveError("Subject is required for Email templates.");
      return;
    }
    if (unknownPlaceholders.length > 0) {
      setSaveError(`Unknown placeholders detected: ${unknownPlaceholders.join(", ")}. Please remove them before saving.`);
      return;
    }

    setIsSaving(true);
    try {
      const payload = {
        name: name.trim(),
        category,
        language,
        channel_hint: channelHint,
        subject: subject.trim(),
        content: content.trim(),
        is_active: isActive,
      };

      if (mode === "create") {
        const created = await createTemplateApi(payload);
        setSuccessMessage("Message template created successfully.");
        router.push(`/templates/${created.id}`);
      } else if (templateId) {
        await updateTemplateApi(templateId, payload);
        refreshTemplate();
        setSuccessMessage("Message template saved successfully.");
      }
    } catch (err: unknown) {
      const parsed = parseApiError(err);
      setSaveError(parsed.message);
    } finally {
      setIsSaving(false);
    }
  };

  const handleAction = async () => {
    if (!templateId || !confirmDialog) return;
    if (confirmDialog === "duplicate") {
      const copy = await duplicateTemplateApi(templateId);
      router.push(`/templates/${copy.id}`);
    } else if (confirmDialog === "deactivate") {
      await deactivateTemplateApi(templateId);
      refreshTemplate();
      setIsActive(false);
    } else if (confirmDialog === "activate") {
      await activateTemplateApi(templateId);
      refreshTemplate();
      setIsActive(true);
    }
  };

  return (
    <AuthGate permission="templates.view">
      <AppShell
        title={mode === "create" ? "Create Message Template" : name || "Edit Template"}
        breadcrumb={`Workspace / Templates / ${mode === "create" ? "Create" : "Edit"}`}
      >
        <div className="space-y-6 pb-12">
          {/* Header */}
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                  {mode === "create" ? "Create Message Template" : "Edit Message Template"}
                </h1>
                {mode === "edit" && template && (
                  <Badge variant={template.is_active ? "approved" : "neutral"}>
                    {template.is_active ? "Active" : "Inactive"}
                  </Badge>
                )}
              </div>
              <p className="mt-1 text-sm text-[#5B607A]">
                Build reusable content with recipient and campaign details that are filled in automatically.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <Link
                href="/templates"
                className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
              >
                Cancel
              </Link>

              {mode === "edit" && canWrite && (
                <button
                  type="button"
                  onClick={() => setConfirmDialog("duplicate")}
                  className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
                >
                  Duplicate
                </button>
              )}

              {mode === "edit" && canManage && (
                isActive ? (
                  <button
                    type="button"
                    onClick={() => setConfirmDialog("deactivate")}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2 text-sm font-semibold text-[#5B607A] transition-colors hover:bg-[#F4F3FB]"
                  >
                    Deactivate
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmDialog("activate")}
                    className="inline-flex items-center gap-2 rounded-md border border-[#6D4FD3] bg-white px-4 py-2 text-sm font-semibold text-[#6D4FD3] transition-colors hover:bg-[#F4F3FB]"
                  >
                    Activate
                  </button>
                )
              )}

              <Can permission="templates.write">
                <Button
                  onClick={handleSubmit}
                  disabled={isSaving}
                  className="bg-[#6D4FD3] text-white hover:bg-[#5B3EC2]"
                >
                  {isSaving ? (
                    <>
                      <LoaderIcon size={16} className="animate-spin" />
                      <span>Saving…</span>
                    </>
                  ) : (
                    <span>Save Template</span>
                  )}
                </Button>
              </Can>
            </div>
          </div>

          {/* Feedback banners */}
          {loadError && (
            <InlineAlert tone="error" title="Could not load template">
              {loadError.message}
            </InlineAlert>
          )}

          {saveError && (
            <InlineAlert tone="error" title="Validation Error">
              {saveError}
            </InlineAlert>
          )}

          {successMessage && (
            <InlineAlert tone="success" title="Success">
              {successMessage}
            </InlineAlert>
          )}

          {isLoading ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-[#E3E1F1] bg-white py-20">
              <LoaderIcon size={24} className="animate-spin text-[#6D4FD3]" />
              <p className="mt-2 text-xs text-[#5B607A]">Loading template details…</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              {/* Left Column: Form */}
              <div className="space-y-6 lg:col-span-7">
                <div className="rounded-lg border border-[#E3E1F1] bg-white p-5 space-y-4">
                  {/* Template Name */}
                  <div>
                    <label htmlFor="name" className="block text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
                      Template Name <span className="text-[#DC2626]">*</span>
                    </label>
                    <input
                      id="name"
                      type="text"
                      placeholder="e.g. Public Health Awareness — Hindi"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      maxLength={200}
                      className="mt-1.5 block w-full rounded-md border border-[#E3E1F1] bg-white px-3 py-2 text-sm text-[#0F1222] placeholder-[#8C8FA7] focus:border-[#6D4FD3] focus:outline-hidden"
                    />
                    <p className="mt-1 text-[11px] text-[#8C8FA7] text-right">{name.length} / 200</p>
                  </div>

                  {/* Category & Language */}
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div>
                      <label htmlFor="category" className="block text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
                        Category <span className="text-[#DC2626]">*</span>
                      </label>
                      <select
                        id="category"
                        value={category}
                        onChange={(e) => setCategory(e.target.value as TemplateCategory)}
                        className="mt-1.5 block w-full rounded-md border border-[#E3E1F1] bg-white px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-hidden"
                      >
                        {TEMPLATE_CATEGORIES.map((c) => (
                          <option key={c.value} value={c.value}>
                            {c.label}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label htmlFor="language" className="block text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
                        Language <span className="text-[#DC2626]">*</span>
                      </label>
                      <select
                        id="language"
                        value={language}
                        onChange={(e) => setLanguage(e.target.value)}
                        className="mt-1.5 block w-full rounded-md border border-[#E3E1F1] bg-white px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-hidden"
                      >
                        {INDIAN_LANGUAGES.map((l) => (
                          <option key={l.code} value={l.code}>
                            {l.name} ({l.code})
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {/* Channel Hint */}
                  <div>
                    <label htmlFor="channel" className="block text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
                      Channel Hint
                    </label>
                    <select
                      id="channel"
                      value={channelHint}
                      onChange={(e) => setChannelHint(e.target.value as ChannelHint)}
                      className="mt-1.5 block w-full rounded-md border border-[#E3E1F1] bg-white px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-hidden"
                    >
                      {CHANNEL_HINTS.map((c) => (
                        <option key={c.value} value={c.value}>
                          {c.label}
                        </option>
                      ))}
                    </select>
                    <p className="mt-1 text-[11px] text-[#5B607A]">
                      Specifies if this template is tailored for a specific channel or suitable for any channel.
                    </p>
                  </div>

                  {/* Subject */}
                  <div>
                    <div className="flex items-center justify-between">
                      <label htmlFor="subject" className="block text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
                        Subject {channelHint === "EMAIL" && <span className="text-[#DC2626]">* (Required for Email)</span>}
                      </label>
                      <span className="text-[11px] text-[#8C8FA7]">{subject.length} / 200</span>
                    </div>
                    <input
                      id="subject"
                      type="text"
                      placeholder="Enter an email subject (required for Email templates)."
                      value={subject}
                      onChange={(e) => setSubject(e.target.value)}
                      maxLength={200}
                      className="mt-1.5 block w-full rounded-md border border-[#E3E1F1] bg-white px-3 py-2 text-sm text-[#0F1222] placeholder-[#8C8FA7] focus:border-[#6D4FD3] focus:outline-hidden"
                    />
                  </div>

                  {/* Content */}
                  <div>
                    <div className="flex items-center justify-between">
                      <label htmlFor="content" className="block text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
                        Content <span className="text-[#DC2626]">*</span>
                      </label>
                      <div className="flex items-center gap-3">
                        {channelHint === "SMS" && (
                          <span className="text-[11px] font-medium text-[#6D4FD3] bg-[#F4F3FB] px-2 py-0.5 rounded">
                            Approx. {smsSegments.count} SMS segment{smsSegments.count !== 1 ? "s" : ""}
                            {smsSegments.isUnicode ? " (Unicode / 70 chars)" : " (Standard / 160 chars)"}
                          </span>
                        )}
                        <span className="text-[11px] text-[#8C8FA7]">{content.length} / 5000</span>
                      </div>
                    </div>
                    <textarea
                      id="content"
                      ref={contentTextareaRef}
                      rows={8}
                      placeholder="Write your message. Use supported placeholders to personalize it."
                      value={content}
                      onChange={(e) => setContent(e.target.value)}
                      maxLength={5000}
                      className="mt-1.5 block w-full rounded-md border border-[#E3E1F1] bg-white p-3 font-mono text-sm text-[#0F1222] placeholder-[#8C8FA7] focus:border-[#6D4FD3] focus:outline-hidden"
                    />
                  </div>

                  {/* Unknown Placeholders Warning */}
                  {unknownPlaceholders.length > 0 && (
                    <div className="rounded-md border border-[#FCA5A5] bg-[#FEF2F2] p-3 text-xs text-[#DC2626]">
                      <p className="font-semibold flex items-center gap-1.5">
                        <AlertTriangleIcon size={14} />
                        Invalid Placeholders Detected
                      </p>
                      <p className="mt-1">
                        The following placeholders are not supported: <strong>{unknownPlaceholders.join(", ")}</strong>. Please remove or replace them.
                      </p>
                    </div>
                  )}

                  {/* Available Placeholders Collapsible Reference */}
                  <div className="rounded-md border border-[#E3E1F1] bg-[#F4F3FB]/40">
                    <button
                      type="button"
                      onClick={() => setShowPlaceholders((p) => !p)}
                      className="flex w-full items-center justify-between px-3.5 py-2.5 text-xs font-semibold text-[#0F1222]"
                    >
                      <span className="flex items-center gap-2">
                        <InfoIcon size={14} className="text-[#6D4FD3]" />
                        Available Placeholders (Click to insert)
                      </span>
                      {showPlaceholders ? <ChevronDownIcon size={14} /> : <ChevronRightIcon size={14} />}
                    </button>

                    {showPlaceholders && (
                      <div className="border-t border-[#E3E1F1] p-3 grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {AVAILABLE_PLACEHOLDERS.map((p) => (
                          <button
                            key={p.name}
                            type="button"
                            onClick={() => insertPlaceholder(p.name)}
                            className="flex flex-col items-start rounded border border-[#E3E1F1] bg-white p-2 text-left transition-colors hover:border-[#6D4FD3] hover:bg-[#F4F3FB]"
                          >
                            <span className="font-mono text-xs font-semibold text-[#6D4FD3]">
                              {`{{${p.name}}}`}
                            </span>
                            <span className="text-[11px] text-[#5B607A] mt-0.5 line-clamp-1">
                              {p.description}
                            </span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Right Column: Live Preview Panel */}
              <div className="space-y-4 lg:col-span-5">
                <div className="sticky top-6 rounded-lg border border-[#E3E1F1] bg-white p-5 shadow-xs">
                  <div className="flex items-center justify-between border-b border-[#E3E1F1] pb-3">
                    <div>
                      <h2 className="text-sm font-bold uppercase tracking-wider text-[#0F1222]">
                        Live Preview
                      </h2>
                      <p className="text-xs text-[#5B607A] mt-0.5">
                        See how your message will appear with sample recipient details.
                      </p>
                    </div>
                    <span className="rounded bg-[#F4F3FB] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#6D4FD3]">
                      Preview
                    </span>
                  </div>

                  {/* Missing Values Notice */}
                  {missingValues.length > 0 && (
                    <div className="mt-3 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-2.5 text-xs text-[#B45309]">
                      <span className="font-semibold">Missing values warning: </span>
                      <span>The following placeholders currently have empty preview values: <strong>{missingValues.join(", ")}</strong>.</span>
                    </div>
                  )}

                  <div className="mt-4 space-y-3">
                    {/* Channel & Language info badge */}
                    <div className="flex items-center gap-2 text-xs text-[#5B607A]">
                      <span className="rounded border border-[#E3E1F1] bg-[#F4F3FB] px-2 py-0.5 font-medium">
                        {channelHint}
                      </span>
                      <span>·</span>
                      <span className="font-medium">
                        {INDIAN_LANGUAGES.find((l) => l.code === language)?.name || language}
                      </span>
                    </div>

                    {/* Subject Preview */}
                    <div>
                      <dt className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                        Subject
                      </dt>
                      <dd className="mt-1 rounded-md border border-[#E3E1F1] bg-[#F4F3FB]/30 p-2.5 text-sm text-[#0F1222] min-h-[38px]">
                        {previewSubject.rendered || <span className="text-[#8C8FA7] italic">No subject entered</span>}
                      </dd>
                    </div>

                    {/* Content Preview */}
                    <div>
                      <dt className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                        Body
                      </dt>
                      <dd className="mt-1 rounded-md border border-[#E3E1F1] bg-[#F4F3FB]/30 p-3 text-sm text-[#0F1222] whitespace-pre-wrap min-h-[160px]">
                        {previewContent.rendered || <span className="text-[#8C8FA7] italic">No content entered</span>}
                      </dd>
                    </div>

                    <p className="text-[11px] text-[#8C8FA7] italic text-center pt-2">
                      Live preview is rendered with sample data — not a sent message.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Confirm Dialog */}
          {confirmDialog && (
            <ConfirmActionDialog
              title={
                confirmDialog === "duplicate"
                  ? "Duplicate Template"
                  : confirmDialog === "activate"
                  ? "Activate Template"
                  : "Deactivate Template"
              }
              description={
                confirmDialog === "duplicate"
                  ? `Create a duplicate copy of this template?`
                  : confirmDialog === "activate"
                  ? `Activate this template to make it available for campaigns?`
                  : `Deactivate this template? It cannot be linked to any new campaigns.`
              }
              confirmLabel={
                confirmDialog === "duplicate"
                  ? "Duplicate"
                  : confirmDialog === "activate"
                  ? "Activate"
                  : "Deactivate"
              }
              onClose={() => setConfirmDialog(null)}
              onConfirm={handleAction}
              onSuccess={() => setConfirmDialog(null)}
            />
          )}
        </div>
      </AppShell>
    </AuthGate>
  );
}
