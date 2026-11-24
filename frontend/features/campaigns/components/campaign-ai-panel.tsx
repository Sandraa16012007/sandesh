"use client";

import React, { useState, useCallback } from "react";
import {
  SparklesIcon,
  CopyIcon,
  RefreshIcon,
  LoaderIcon,
  CheckIcon,
  AlertTriangleIcon,
  FileTextIcon,
  MailIcon,
} from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { InlineAlert } from "@/features/users/components/inline-alert";
import {
  Campaign,
  GenerateCampaignContentResponse,
  ChannelVariant,
} from "@/types/campaigns";
import { generateCampaignContentApi } from "@/api/campaigns";

interface CampaignAiPanelProps {
  campaign: Campaign;
  canEdit: boolean;
}

const TONES = [
  { value: "informative", label: "Informative" },
  { value: "urgent", label: "Urgent" },
  { value: "empathetic", label: "Empathetic" },
  { value: "formal", label: "Formal" },
  { value: "encouraging", label: "Encouraging" },
];

const AVAILABLE_CHANNELS = [
  { value: "EMAIL", label: "Email" },
  { value: "SMS", label: "SMS (<160 chars)" },
  { value: "WHATSAPP", label: "WhatsApp" },
  { value: "PUSH", label: "Web Push" },
  { value: "WEB", label: "Web Broadcast" },
];

export function CampaignAiPanel({ campaign, canEdit }: CampaignAiPanelProps) {
  const isDraft = campaign.status === "DRAFT";

  // Form State
  const [instructions, setInstructions] = useState("");
  const [tone, setTone] = useState("informative");
  const [selectedChannels, setSelectedChannels] = useState<string[]>([
    "EMAIL",
    "SMS",
    "WHATSAPP",
  ]);

  // Request & Response State
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<{ message: string; retryAfter?: number } | null>(null);
  const [generatedData, setGeneratedData] = useState<GenerateCampaignContentResponse | null>(null);

  // Editable preview copies
  const [editableSubject, setEditableSubject] = useState("");
  const [editableContent, setEditableContent] = useState("");
  const [editableVariants, setEditableVariants] = useState<
    Record<string, { subject?: string; content: string }>
  >({});
  const [activeVariantTab, setActiveVariantTab] = useState<string>("EMAIL");
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const toggleChannel = useCallback((channel: string) => {
    setSelectedChannels((prev) =>
      prev.includes(channel)
        ? prev.filter((c) => c !== channel)
        : [...prev, channel]
    );
  }, []);

  const handleCopy = useCallback((text: string, key: string) => {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(text).then(() => {
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 2000);
    });
  }, []);

  const handleGenerate = useCallback(
    async (actionType: "generate" | "regenerate" | "shorten" | "expand" = "generate") => {
      if (isGenerating || !isDraft || !canEdit) return;

      setIsGenerating(true);
      setError(null);

      try {
        const response = await generateCampaignContentApi(campaign.id, {
          instructions: instructions.trim(),
          action_type: actionType,
          channels: selectedChannels.length > 0 ? selectedChannels : ["EMAIL", "SMS", "WHATSAPP"],
          tone,
        });

        setGeneratedData(response);
        setEditableSubject(response.subject || "");
        setEditableContent(response.content || "");

        const variantMap: Record<string, { subject?: string; content: string }> = {};
        response.variants.forEach((v) => {
          variantMap[v.channel] = {
            subject: v.subject || "",
            content: v.content || "",
          };
        });
        setEditableVariants(variantMap);

        if (response.variants.length > 0) {
          setActiveVariantTab(response.variants[0].channel);
        }
      } catch (err: any) {
        const status = err?.response?.status;
        const errData = err?.response?.data;
        const errDetail = errData?.error?.message || errData?.detail || err?.message || "Generation request failed.";
        const retryAfterHdr = err?.response?.headers?.["retry-after"];
        const retryAfterVal = retryAfterHdr ? parseInt(retryAfterHdr, 10) : errData?.error?.details?.retry_after;

        if (status === 429) {
          setError({
            message: `Rate limit exceeded (maximum 2 Gemini API attempts per rolling 60 seconds). Please wait ${retryAfterVal || 60} seconds before retrying.`,
            retryAfter: retryAfterVal || 60,
          });
        } else if (status === 403) {
          setError({
            message: "Permission denied: Only the campaign creator or managers can generate content.",
          });
        } else if (status === 400) {
          setError({
            message: errDetail || "Invalid campaign state or generation parameters.",
          });
        } else if (status === 504) {
          setError({
            message: "AI generation request timed out. Please try again.",
          });
        } else {
          setError({
            message: errDetail || "An unexpected error occurred during AI content generation.",
          });
        }
      } finally {
        setIsGenerating(false);
      }
    },
    [campaign.id, instructions, selectedChannels, tone, isGenerating, isDraft, canEdit]
  );

  return (
    <div className="space-y-6">
      {/* Top Banner / Guidance */}
      <div className="rounded-lg border border-[#E3E1F1] bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F4F3FB] text-[#6D4FD3]">
                <SparklesIcon size={18} />
              </span>
              <h2 className="text-lg font-bold text-[#0F1222]">
                Generate Campaign Copy with AI
              </h2>
              <Badge variant="purple">SANDESH AI Engine</Badge>
            </div>
            <p className="mt-2 text-xs text-[#5B607A]">
              Generates structured public notifications, personalization placeholders, and multi-channel
              variants (Email, SMS, WhatsApp) based on the campaign objectives and category.
            </p>
          </div>
          <div className="shrink-0 text-right">
            <span className="inline-block rounded-md bg-[#F4F3FB] px-2.5 py-1 text-[11px] font-medium text-[#6D4FD3]">
              Unsaved Draft Preview · 2 RPM limit
            </span>
          </div>
        </div>

        {!isDraft && (
          <div className="mt-4">
            <InlineAlert tone="info" title="Read-only: Campaign not in Draft">
              AI content generation is only allowed for campaigns currently in DRAFT status.
            </InlineAlert>
          </div>
        )}

        {isDraft && (
          <div className="mt-6 space-y-4">
            {/* Context Summary */}
            <div className="rounded-md border border-[#E3E1F1]/80 bg-[#F9F9FE] p-3 text-xs text-[#5B607A]">
              <div className="grid gap-2 sm:grid-cols-3">
                <div>
                  <span className="font-semibold text-[#0F1222]">Category:</span>{" "}
                  {campaign.category_display || campaign.category}
                </div>
                <div>
                  <span className="font-semibold text-[#0F1222]">Target Segment:</span>{" "}
                  {campaign.segment_name || "General Audience"}
                </div>
                <div>
                  <span className="font-semibold text-[#0F1222]">Base Objective:</span>{" "}
                  <span className="line-clamp-1 italic">
                    {campaign.objectives || campaign.description || campaign.title}
                  </span>
                </div>
              </div>
            </div>

            {/* Optional Instructions */}
            <div>
              <label
                htmlFor="ai-instructions"
                className="block text-xs font-semibold text-[#0F1222]"
              >
                Focus Instructions / Highlights (Optional)
              </label>
              <textarea
                id="ai-instructions"
                rows={2}
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
                placeholder="e.g. Focus on elderly residents, highlight free transport to health centers, emphasize Sunday timings 9 AM - 4 PM..."
                disabled={isGenerating || !canEdit}
                className="mt-1 w-full rounded-md border border-[#E3E1F1] p-3 text-sm text-[#0F1222] placeholder:text-[#5B607A]/60 focus:border-[#6D4FD3] focus:outline-none focus:ring-1 focus:ring-[#6D4FD3]"
              />
            </div>

            {/* Tone & Channels */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-[#0F1222]">
                  Communication Tone
                </label>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {TONES.map((t) => (
                    <button
                      key={t.value}
                      type="button"
                      onClick={() => setTone(t.value)}
                      disabled={isGenerating || !canEdit}
                      className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                        tone === t.value
                          ? "bg-[#6D4FD3] text-white"
                          : "border border-[#E3E1F1] bg-white text-[#5B607A] hover:bg-[#F4F3FB]"
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#0F1222]">
                  Channels to Generate Variants
                </label>
                <div className="mt-1.5 flex flex-wrap gap-3">
                  {AVAILABLE_CHANNELS.map((ch) => (
                    <label
                      key={ch.value}
                      className="inline-flex items-center gap-1.5 text-xs text-[#0F1222]"
                    >
                      <input
                        type="checkbox"
                        checked={selectedChannels.includes(ch.value)}
                        onChange={() => toggleChannel(ch.value)}
                        disabled={isGenerating || !canEdit}
                        className="rounded border-[#E3E1F1] text-[#6D4FD3] focus:ring-[#6D4FD3]"
                      />
                      {ch.label}
                    </label>
                  ))}
                </div>
              </div>
            </div>

            {/* Error Message */}
            {error && (
              <div className="mt-3">
                <InlineAlert tone="error" title="AI Generation Notice">
                  {error.message}
                </InlineAlert>
              </div>
            )}

            {/* Generate Trigger Button */}
            <div className="pt-2">
              <button
                type="button"
                onClick={() => handleGenerate("generate")}
                disabled={isGenerating || !canEdit}
                className="inline-flex items-center gap-2 rounded-md bg-[#6D4FD3] px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-[#5B3FBD] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isGenerating ? (
                  <>
                    <LoaderIcon size={16} className="animate-spin" />
                    Generating with AI…
                  </>
                ) : (
                  <>
                    <SparklesIcon size={16} />
                    Generate Campaign Copy
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Loading State Skeleton */}
      {isGenerating && (
        <div className="flex flex-col items-center justify-center rounded-lg border border-[#E3E1F1] bg-white py-16 text-center shadow-xs">
          <LoaderIcon size={28} className="animate-spin text-[#6D4FD3]" />
          <p className="mt-3 text-sm font-semibold text-[#0F1222]">
            Synthesizing Localized Campaign Content
          </p>
          <p className="mt-1 max-w-md text-xs text-[#5B607A]">
            SANDESH AI is structuring public interest messaging, checking constraints, and generating
            channel variants for Email, SMS and WhatsApp.
          </p>
        </div>
      )}

      {/* Structured Output Preview Section */}
      {generatedData && !isGenerating && (
        <div className="space-y-6">
          {/* Quick Actions Header */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E3E1F1] bg-white p-4 shadow-xs">
            <div className="flex items-center gap-2">
              <Badge variant="purple">{generatedData.provider.toUpperCase()} ENGINE</Badge>
              <span className="text-xs text-[#5B607A]">
                Est. read time: ~{generatedData.estimated_reading_time_seconds}s
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => handleGenerate("shorten")}
                disabled={isGenerating || !canEdit}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#E3E1F1] bg-white px-3 py-1.5 text-xs font-medium text-[#0F1222] hover:bg-[#F4F3FB]"
                title="Make content shorter and more concise"
              >
                Shorten
              </button>
              <button
                type="button"
                onClick={() => handleGenerate("expand")}
                disabled={isGenerating || !canEdit}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#E3E1F1] bg-white px-3 py-1.5 text-xs font-medium text-[#0F1222] hover:bg-[#F4F3FB]"
                title="Expand with more detail and context"
              >
                Expand
              </button>
              <button
                type="button"
                onClick={() => handleGenerate("regenerate")}
                disabled={isGenerating || !canEdit}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#E3E1F1] bg-white px-3 py-1.5 text-xs font-medium text-[#0F1222] hover:bg-[#F4F3FB]"
                title="Regenerate another version"
              >
                <RefreshIcon size={14} />
                Regenerate
              </button>
            </div>
          </div>

          {/* Master Content (Editable) */}
          <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
            <div className="flex items-center justify-between border-b border-[#E3E1F1] px-5 py-3.5">
              <div className="flex items-center gap-2">
                <FileTextIcon size={16} className="text-[#6D4FD3]" />
                <h3 className="text-sm font-semibold text-[#0F1222]">
                  Master Campaign Message (Editable)
                </h3>
              </div>
              <button
                type="button"
                onClick={() =>
                  handleCopy(
                    `Subject: ${editableSubject}\n\n${editableContent}`,
                    "master"
                  )
                }
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[#6D4FD3] hover:underline"
              >
                {copiedKey === "master" ? (
                  <>
                    <CheckIcon size={14} className="text-emerald-600" />
                    <span className="text-emerald-600">Copied!</span>
                  </>
                ) : (
                  <>
                    <CopyIcon size={14} />
                    Copy Master
                  </>
                )}
              </button>
            </div>

            <div className="space-y-4 p-5">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                  Subject Line / Primary Headline
                </label>
                <input
                  type="text"
                  value={editableSubject}
                  onChange={(e) => setEditableSubject(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[#E3E1F1] p-2.5 text-sm font-medium text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                />
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Master Message Body
                  </label>
                  <span className="text-[11px] text-[#5B607A]">
                    {editableContent.length} characters
                  </span>
                </div>
                <textarea
                  rows={6}
                  value={editableContent}
                  onChange={(e) => setEditableContent(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[#E3E1F1] p-3 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                />
              </div>

              {/* Detected Placeholders */}
              {generatedData.placeholders && generatedData.placeholders.length > 0 && (
                <div>
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Detected Personalization Placeholders:
                  </span>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {generatedData.placeholders.map((p) => (
                      <span
                        key={p}
                        className="rounded-md bg-[#F4F3FB] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#6D4FD3]"
                      >
                        {`{{${p}}}`}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Multi-Channel Tailored Variants */}
          {generatedData.variants && generatedData.variants.length > 0 && (
            <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
              <div className="border-b border-[#E3E1F1] px-5 py-3">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-semibold text-[#0F1222]">
                      Multi-Channel Variants
                    </h3>
                    <p className="text-[11px] text-[#5B607A]">
                      Channel-optimized messages tailored for character limits and formatting conventions.
                    </p>
                  </div>
                </div>

                {/* Variant Tabs */}
                <div className="mt-3 flex gap-2">
                  {generatedData.variants.map((v) => (
                    <button
                      key={v.channel}
                      type="button"
                      onClick={() => setActiveVariantTab(v.channel)}
                      className={`rounded-md px-3 py-1 text-xs font-semibold transition-colors ${
                        activeVariantTab === v.channel
                          ? "bg-[#6D4FD3] text-white"
                          : "border border-[#E3E1F1] bg-[#F9F9FE] text-[#5B607A] hover:bg-[#F4F3FB]"
                      }`}
                    >
                      {v.channel}
                      {v.channel === "SMS" && (
                        <span className="ml-1 text-[10px] opacity-80">
                          ({editableVariants[v.channel]?.content.length || v.char_count}/160)
                        </span>
                      )}
                    </button>
                  ))}
                </div>
              </div>

              {/* Active Variant Content Card */}
              {generatedData.variants
                .filter((v) => v.channel === activeVariantTab)
                .map((v) => {
                  const currentText =
                    editableVariants[v.channel]?.content ?? v.content;
                  const currentSubject =
                    editableVariants[v.channel]?.subject ?? v.subject ?? "";

                  return (
                    <div key={v.channel} className="space-y-4 p-5">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-[#0F1222]">
                          {v.channel} Message Content (Editable)
                        </span>
                        <div className="flex items-center gap-3">
                          <span
                            className={`text-xs font-medium ${
                              v.channel === "SMS" && currentText.length > 160
                                ? "text-red-600 font-bold"
                                : "text-[#5B607A]"
                            }`}
                          >
                            {currentText.length} characters
                            {v.channel === "SMS" && " (Max: 160)"}
                          </span>
                          <button
                            type="button"
                            onClick={() => handleCopy(currentText, `var_${v.channel}`)}
                            className="inline-flex items-center gap-1.5 text-xs font-medium text-[#6D4FD3] hover:underline"
                          >
                            {copiedKey === `var_${v.channel}` ? (
                              <>
                                <CheckIcon size={14} className="text-emerald-600" />
                                <span className="text-emerald-600">Copied!</span>
                              </>
                            ) : (
                              <>
                                <CopyIcon size={14} />
                                Copy
                              </>
                            )}
                          </button>
                        </div>
                      </div>

                      {v.subject !== null && v.subject !== undefined && (
                        <div>
                          <label className="block text-[11px] font-semibold text-[#5B607A]">
                            Variant Subject
                          </label>
                          <input
                            type="text"
                            value={currentSubject}
                            onChange={(e) =>
                              setEditableVariants((prev) => ({
                                ...prev,
                                [v.channel]: {
                                  ...prev[v.channel],
                                  subject: e.target.value,
                                },
                              }))
                            }
                            className="mt-1 w-full rounded-md border border-[#E3E1F1] p-2 text-xs text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                          />
                        </div>
                      )}

                      <div>
                        <textarea
                          rows={v.channel === "SMS" ? 3 : 5}
                          value={currentText}
                          onChange={(e) =>
                            setEditableVariants((prev) => ({
                              ...prev,
                              [v.channel]: {
                                ...prev[v.channel],
                                content: e.target.value,
                              },
                            }))
                          }
                          className="w-full rounded-md border border-[#E3E1F1] p-3 text-xs text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                        />
                      </div>
                    </div>
                  );
                })}
            </div>
          )}

          <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            <span className="font-semibold">Notice:</span> This is an unsaved AI preview.
            When you are satisfied with the copy, copy it and paste it into your Message Templates
            tab to link it with this campaign before submitting for approval.
          </div>
        </div>
      )}
    </div>
  );
}
