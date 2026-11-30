"use client";

import React, { useMemo, useState, useEffect } from "react";

import {
  LoaderIcon,
  PlusIcon,
  TemplatesIcon,
} from "@/components/icons";
import { Button } from "@/components/ui/button";
import {
  linkCampaignTemplateApi,
  setDefaultCampaignTemplateApi,
  unlinkCampaignTemplateApi,
} from "@/api/campaigns";
import { listTemplatesApi, previewCampaignTemplateApi } from "@/api/templates";
import { parseApiError } from "@/lib/api-error";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { formatDateTime } from "@/features/users/utils";
import type { Campaign, CampaignLinkedTemplate } from "@/types/campaigns";
import type { MessageTemplate, TemplatePreviewResponse } from "@/types/templates";

interface CampaignTemplatesTabProps {
  campaign: Campaign;
  canManage: boolean;
  onRefresh: () => void;
}

export function CampaignTemplatesTab({
  campaign,
  canManage,
  onRefresh,
}: CampaignTemplatesTabProps) {
  const isDraft = campaign.status === "DRAFT";

  // Modal for linking template
  const [showAddModal, setShowAddModal] = useState(false);
  const [showAllCategories, setShowAllCategories] = useState(false);
  const [availableTemplates, setAvailableTemplates] = useState<MessageTemplate[]>([]);
  const [isLoadingAvailable, setIsLoadingAvailable] = useState(false);
  const [linkError, setLinkError] = useState<string | null>(null);

  // Unlink confirm dialog
  const [unlinkTarget, setUnlinkTarget] = useState<CampaignLinkedTemplate | null>(null);

  // Preview state
  const [userSelectedTemplateId, setUserSelectedTemplateId] = useState<number | null>(null);
  const [previewData, setPreviewData] = useState<TemplatePreviewResponse | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const defaultTmpl = campaign.linked_templates.find((t) => t.is_default);
  const fallbackId = defaultTmpl?.template_id ?? campaign.linked_templates[0]?.template_id ?? null;
  const effectiveTemplateId =
    userSelectedTemplateId && campaign.linked_templates.some((t) => t.template_id === userSelectedTemplateId)
      ? userSelectedTemplateId
      : fallbackId;

  const openAddModal = () => {
    setShowAddModal(true);
    setIsLoadingAvailable(true);
    setLinkError(null);
    listTemplatesApi({
      is_active: true,
      category: showAllCategories ? undefined : campaign.category,
      page_size: 100,
    })
      .then((data) => {
        setAvailableTemplates(data.results);
      })
      .catch((err: unknown) => {
        setLinkError(parseApiError(err).message);
      })
      .finally(() => {
        setIsLoadingAvailable(false);
      });
  };

  const handleToggleCategories = (showAll: boolean) => {
    setShowAllCategories(showAll);
    setIsLoadingAvailable(true);
    listTemplatesApi({
      is_active: true,
      category: showAll ? undefined : campaign.category,
      page_size: 100,
    })
      .then((data) => {
        setAvailableTemplates(data.results);
      })
      .catch((err: unknown) => {
        setLinkError(parseApiError(err).message);
      })
      .finally(() => {
        setIsLoadingAvailable(false);
      });
  };

  // Filter out templates that are already linked or whose language is already linked
  const filteredAvailable = useMemo(() => {
    const linkedIds = new Set(campaign.linked_templates.map((t) => t.template_id));
    const linkedLanguages = new Set(campaign.linked_templates.map((t) => t.language));
    return availableTemplates.filter(
      (t) => !t.requires_content_review && !linkedIds.has(t.id) && !linkedLanguages.has(t.language)
    );
  }, [availableTemplates, campaign.linked_templates]);

  // Link a template
  const handleLink = async (template: MessageTemplate) => {
    setLinkError(null);
    try {
      await linkCampaignTemplateApi(campaign.id, {
        template_id: template.id,
        language: template.language,
      });
      setShowAddModal(false);
      onRefresh();
    } catch (err: unknown) {
      setLinkError(parseApiError(err).message);
    }
  };

  // Set default template
  const handleSetDefault = async (tmpl: CampaignLinkedTemplate) => {
    try {
      await setDefaultCampaignTemplateApi(campaign.id, tmpl.template_id, true);
      onRefresh();
    } catch {
      onRefresh();
    }
  };

  // Unlink template confirm
  const handleUnlinkConfirm = async () => {
    if (!unlinkTarget) return;
    await unlinkCampaignTemplateApi(campaign.id, unlinkTarget.template_id);
  };

  // Auto-fetch preview when effective template changes
  useEffect(() => {
    if (!effectiveTemplateId) {
      return;
    }
    let isActive = true;
    previewCampaignTemplateApi(campaign.id, {
      template_id: effectiveTemplateId,
    })
      .then((data) => {
        if (!isActive) return;
        setPreviewData(data);
        setPreviewError(null);
        setIsLoadingPreview(false);
      })
      .catch((err: unknown) => {
        if (!isActive) return;
        setPreviewError(parseApiError(err).message);
        setIsLoadingPreview(false);
      });

    return () => {
      isActive = false;
    };
  }, [campaign.id, effectiveTemplateId]);

  return (
    <div className="space-y-6">
      {/* Linked Templates Card */}
      <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
        <div className="flex flex-col gap-2 border-b border-[#E3E1F1]/70 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
              Linked Templates
            </h2>
            <p className="mt-1 text-xs text-[#5B607A]">
              Connect multilingual templates to this campaign. Exactly one template per language, with one default language.
            </p>
          </div>

          {isDraft && canManage && (
            <Button
              type="button"
              onClick={openAddModal}
              className="inline-flex items-center gap-1.5 bg-[#6D4FD3] text-xs font-semibold text-white hover:bg-[#5B3EC2]"
            >
              <PlusIcon size={14} />
              <span>Add Template</span>
            </Button>
          )}
        </div>

        {campaign.linked_templates.length === 0 ? (
          <div className="p-8 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-lg bg-[#F4F3FB] text-[#6D4FD3]">
              <TemplatesIcon size={24} />
            </div>
            <p className="mt-3 text-sm font-semibold text-[#0F1222]">
              No templates linked yet. Add at least one template before submitting this campaign for approval.
            </p>
            <p className="mt-1 text-xs text-[#5B607A]">
              Add content in the languages your target audience speaks.
            </p>
            {isDraft && canManage && (
              <Button
                type="button"
                onClick={openAddModal}
                className="mt-4 bg-[#6D4FD3] text-xs font-semibold text-white hover:bg-[#5B3EC2]"
              >
                <PlusIcon size={14} />
                <span>Add Template</span>
              </Button>
            )}
          </div>
        ) : (
          <div className="divide-y divide-[#E3E1F1]/60">
            {campaign.linked_templates.map((tmpl) => (
              <div
                key={`${tmpl.template_id}-${tmpl.language}`}
                className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm text-[#0F1222]">
                      {tmpl.template_name || `Template #${tmpl.template_id}`}
                    </span>
                    {tmpl.is_default && (
                      <span className="rounded bg-[#F4F0FD] px-2 py-0.5 text-[10px] font-semibold text-[#6D4FD3] uppercase tracking-wider">
                        Default Language
                      </span>
                    )}
                    {tmpl.channel_hint && (
                      <span className="rounded bg-[#F4F3FB] px-1.5 py-0.5 text-[10px] font-medium text-[#5B607A]">
                        {tmpl.channel_hint}
                      </span>
                    )}
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[#5B607A]">
                    <span className="font-medium text-[#0F1222]">
                      {tmpl.language_name} ({tmpl.language})
                    </span>
                    <span>·</span>
                    <span>
                      {tmpl.snapshot_at
                        ? `Snapshot frozen on ${formatDateTime(tmpl.snapshot_at)}`
                        : "Live template (frozen upon approval)"}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {isDraft && canManage && !tmpl.is_default && (
                    <button
                      type="button"
                      onClick={() => handleSetDefault(tmpl)}
                      className="rounded border border-[#E3E1F1] bg-white px-2.5 py-1 text-xs font-medium text-[#0F1222] hover:bg-[#F4F3FB]"
                    >
                      Set as Default
                    </button>
                  )}

                  {isDraft && canManage && (
                    <button
                      type="button"
                      onClick={() => setUnlinkTarget(tmpl)}
                      className="rounded border border-[#FCA5A5] bg-white px-2.5 py-1 text-xs font-medium text-[#DC2626] hover:bg-[#FEF2F2]"
                    >
                      Unlink
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Campaign Message Preview Section */}
      {campaign.linked_templates.length > 0 && (
        <div className="rounded-lg border border-[#E3E1F1] bg-white p-5 shadow-xs">
          <div className="border-b border-[#E3E1F1]/70 pb-4">
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h3 className="text-base font-semibold tracking-tight text-[#0F1222]">
                  Preview Campaign Message
                </h3>
                <p className="mt-0.5 text-xs text-[#5B607A]">
                  Choose a template and a sample recipient to see how campaign content will be personalized.
                </p>
              </div>

              {/* Template selector */}
              <div className="flex items-center gap-2">
                <label htmlFor="preview-tmpl" className="text-xs font-medium text-[#5B607A]">
                  Template:
                </label>
                <select
                  id="preview-tmpl"
                  value={effectiveTemplateId ?? ""}
                  onChange={(e) => setUserSelectedTemplateId(Number(e.target.value))}
                  className="rounded-md border border-[#E3E1F1] bg-white px-2.5 py-1.5 text-xs text-[#0F1222] focus:border-[#6D4FD3] focus:outline-hidden"
                >
                  {campaign.linked_templates.map((t) => (
                    <option key={t.template_id} value={t.template_id}>
                      {t.language_name} ({t.language}) {t.is_default ? "— Default" : ""}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          {/* Preview Content */}
          <div className="mt-4">
            {isLoadingPreview ? (
              <div className="flex items-center justify-center py-12 text-xs text-[#5B607A] gap-2">
                <LoaderIcon size={16} className="animate-spin text-[#6D4FD3]" />
                <span>Rendering preview…</span>
              </div>
            ) : previewError ? (
              <InlineAlert tone="error" title="Preview Error">
                {previewError}
              </InlineAlert>
            ) : previewData ? (
              <div className="space-y-3">
                {/* Warnings if any */}
                {previewData.missing_values && previewData.missing_values.length > 0 && (
                  <div className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-2.5 text-xs text-[#B45309]">
                    <span className="font-semibold">Missing values warning: </span>
                    <span>The following placeholders were not resolved: <strong>{previewData.missing_values.join(", ")}</strong>.</span>
                  </div>
                )}

                <div className="flex items-center gap-2 text-xs text-[#5B607A]">
                  <span className="rounded bg-[#F4F3FB] px-2 py-0.5 font-medium text-[#0F1222]">
                    Channel: {previewData.channel_hint}
                  </span>
                  <span>·</span>
                  <span className="font-medium">
                    Language: {previewData.language_name || previewData.language}
                  </span>
                  <span>·</span>
                  <span>
                    Source: {previewData.is_snapshot ? "Frozen Approval Snapshot" : "Live Template Definition"}
                  </span>
                </div>

                {previewData.subject && (
                  <div>
                    <dt className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                      Subject
                    </dt>
                    <dd className="mt-1 rounded-md border border-[#E3E1F1] bg-[#F4F3FB]/40 p-2.5 text-sm font-medium text-[#0F1222]">
                      {previewData.subject}
                    </dd>
                  </div>
                )}

                <div>
                  <dt className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Content Body
                  </dt>
                  <dd className="mt-1 rounded-md border border-[#E3E1F1] bg-[#F4F3FB]/40 p-3.5 text-sm text-[#0F1222] whitespace-pre-wrap leading-relaxed">
                    {previewData.content}
                  </dd>
                </div>

                <p className="pt-2 text-center text-[11px] text-[#8C8FA7] italic">
                  Note: This is a preview personalizing with sample recipient data, not a sent message.
                </p>
              </div>
            ) : null}
          </div>
        </div>
      )}

      {/* Add Template Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-2xl rounded-lg border border-[#E3E1F1] bg-white p-5 shadow-xl max-h-[90vh] flex flex-col">
            <div className="flex items-center justify-between border-b border-[#E3E1F1] pb-3">
              <div>
                <h3 className="text-base font-semibold text-[#0F1222]">Add Template to Campaign</h3>
                <p className="text-xs text-[#5B607A] mt-0.5">
                  Select an active message template to link. Only languages not yet linked to this campaign are available.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="text-xs text-[#5B607A] hover:text-[#0F1222]"
              >
                Close
              </button>
            </div>

            {/* Pre-filter toggle */}
            <div className="my-3 flex items-center justify-between rounded-md bg-[#F4F3FB] p-2.5 text-xs">
              <span className="text-[#5B607A]">
                Filtering by campaign category: <strong>{campaign.category_display || campaign.category}</strong>
              </span>
              <button
                type="button"
                onClick={() => handleToggleCategories(!showAllCategories)}
                className="font-semibold text-[#6D4FD3] hover:underline"
              >
                {showAllCategories ? "Show campaign category only" : "Show all categories"}
              </button>
            </div>

            {linkError && (
              <div className="mb-3">
                <InlineAlert tone="error" title="Error linking template">
                  {linkError}
                </InlineAlert>
              </div>
            )}

            {/* Templates picker list */}
            <div className="flex-1 overflow-y-auto divide-y divide-[#E3E1F1]">
              {isLoadingAvailable ? (
                <div className="flex items-center justify-center py-12 text-xs text-[#5B607A] gap-2">
                  <LoaderIcon size={16} className="animate-spin text-[#6D4FD3]" />
                  <span>Loading available templates…</span>
                </div>
              ) : filteredAvailable.length === 0 ? (
                <div className="py-10 text-center text-xs text-[#5B607A]">
                  <p className="font-semibold text-[#0F1222]">No available templates found</p>
                  <p className="mt-1">
                    {showAllCategories
                      ? "All available languages may already be linked, or no matching active templates exist."
                      : "Try clicking 'Show all categories' above, or create a new template first."}
                  </p>
                </div>
              ) : (
                filteredAvailable.map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between p-3 transition-colors hover:bg-[#F4F3FB]/50"
                  >
                    <div>
                      <p className="text-sm font-semibold text-[#0F1222]">{t.name}</p>
                      <p className="text-xs text-[#5B607A]">
                        {t.language_name || t.language} ({t.language}) · {t.channel_hint} · {t.category_display || t.category}
                      </p>
                    </div>
                    <Button
                      type="button"
                      onClick={() => handleLink(t)}
                      className="bg-[#6D4FD3] text-xs font-semibold text-white hover:bg-[#5B3EC2]"
                    >
                      Link Template
                    </Button>
                  </div>
                ))
              )}
            </div>

            <div className="border-t border-[#E3E1F1] pt-3 flex justify-end">
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowAddModal(false)}
                className="text-xs"
              >
                Cancel
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Unlink confirm dialog */}
      {unlinkTarget && (
        <ConfirmActionDialog
          title="Unlink Message Template"
          description={`Are you sure you want to unlink the ${unlinkTarget.language_name} (${unlinkTarget.language}) template from this campaign?`}
          confirmLabel="Unlink Template"
          variant="danger"
          onClose={() => setUnlinkTarget(null)}
          onConfirm={handleUnlinkConfirm}
          onSuccess={() => {
            setUnlinkTarget(null);
            onRefresh();
          }}
        />
      )}
    </div>
  );
}
