"use client";

import React, { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";

import { AuthGate } from "@/components/auth/AuthGate";
import { Can } from "@/components/auth";
import { AppShell } from "@/components/layout/app-shell";
import {
  CheckCircleIcon,
  FileTextIcon,
  LoaderIcon,
  RefreshIcon,
  SparklesIcon,
  UsersIcon,
  XCircleIcon,
} from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { useAppSelector } from "@/lib/store";
import { hasPermission } from "@/lib/permissions";
import { getCampaignActions } from "@/features/campaigns/actions";
import {
  approveCampaignApi,
  cancelCampaignApi,
  deleteCampaignApi,
  rejectCampaignApi,
  revertCampaignApi,
  submitCampaignApi,
} from "@/api/campaigns";
import { useCampaign, useCampaignHistory } from "@/features/campaigns/hooks";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { formatDateTime } from "@/features/users/utils";
import {
  CAMPAIGN_STATUS_BADGE_VARIANT,
  TEMPLATE_REQUIRED_MESSAGE,
} from "@/features/campaigns/constants";
import { CampaignTemplatesTab } from "@/features/campaigns/components/campaign-templates-tab";
import { CampaignAiPanel } from "@/features/campaigns/components/campaign-ai-panel";
import { CampaignDistributionTab } from "@/features/campaigns/components/campaign-distribution-tab";
import { CampaignDeliveryTab } from "@/features/campaigns/components/campaign-delivery-tab";
import { CampaignIntegrationsTab } from "@/features/campaigns/components/campaign-integrations-tab";
import { CampaignEngagementTab } from "@/features/campaigns/components/campaign-engagement-tab";
import { ApprovalCopy } from "@/features/campaigns/components/approval-copy";
import { studioText } from "@/il8n/en/ai-studio";

const CAMPAIGN_TABS = [
  ["overview", "Overview"], ["templates", "Templates"], ["ai", "Generate with AI"],
  ["distribution", "Distribution"], ["delivery", "Delivery"], ["engagement", "Engagement"], ["integrations", "Integrations"],
] as const;
type CampaignTab = (typeof CAMPAIGN_TABS)[number][0];

type CampaignAction =
  | "submit"
  | "approve"
  | "reject"
  | "revert"
  | "cancel"
  | "delete"
  | null;

const REASON_ACTIONS: Record<
  Exclude<CampaignAction, null | "submit" | "approve" | "delete">,
  { title: string; description: string; label: string; variant: "primary" | "danger" }
> = {
  reject: {
    title: "Reject campaign?",
    description:
      "The campaign returns to draft. Provide a reason so the creator knows what to change.",
    label: "Reject",
    variant: "danger",
  },
  revert: {
    title: "Revert to draft?",
    description:
      "Reverting clears the approval and audience snapshot. Provide a reason.",
    label: "Revert to draft",
    variant: "danger",
  },
  cancel: {
    title: "Cancel campaign?",
    description:
      "Cancelled campaigns are terminal and cannot be edited or resubmitted. Provide a reason.",
    label: "Cancel campaign",
    variant: "danger",
  },
};

function DetailRow({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <dt className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
        {label}
      </dt>
      <dd className="mt-1 text-sm text-[#0F1222]">{children || "—"}</dd>
    </div>
  );
}

export default function CampaignDetailPage() {
  return <AuthGate permission="campaigns.view"><CampaignDetailContent /></AuthGate>;
}

function CampaignDetailContent() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  const id = params?.id ? Number(params.id) : null;
  const user = useAppSelector((state) => state.auth.user);

  const { campaign, isLoading, error, refresh } = useCampaign(id);
  const { logs, isLoading: historyLoading, refresh: refreshHistory } =
    useCampaignHistory(id);

  const [action, setAction] = useState<CampaignAction>(null);
  const [reason, setReason] = useState("");
  const [serverError, setServerError] = useState<string | null>(null);
  const tab = searchParams.get("tab");
  const activeTab = CAMPAIGN_TABS.find(([value]) => value === tab)?.[0] ?? "overview";
  const requestedRun = Number(searchParams.get("run"));
  const selectedRun = Number.isSafeInteger(requestedRun) && requestedRun > 0 ? requestedRun : null;

  function setActiveTab(value: CampaignTab, runId?: number | null) {
    const url = new URL(window.location.href);
    if (value === "overview") url.searchParams.delete("tab");
    else url.searchParams.set("tab", value);
    if ((value !== "delivery" && value !== "engagement") || runId === null) url.searchParams.delete("run");
    else if (runId !== undefined) url.searchParams.set("run", String(runId));
    window.history.replaceState(null, "", url);
  }

  const permissions = useMemo(
    () => (campaign ? getCampaignActions(campaign, user) : null),
    [campaign, user]
  );

  const openAction = useCallback((next: CampaignAction) => {
    setServerError(null);
    setReason("");
    setAction(next);
    if (next === "approve") refresh();
  }, [refresh]);

  const afterAction = useCallback(() => {
    setAction(null);
    setReason("");
    refresh();
    refreshHistory();
  }, [refresh, refreshHistory]);

  const runAction = useCallback(async () => {
    if (!campaign || !action) return;
    setServerError(null);
    switch (action) {
      case "submit":
        await submitCampaignApi(campaign.id);
        break;
      case "approve":
        await approveCampaignApi(campaign.id, campaign.approval_summary?.copy_revision);
        break;
      case "reject":
        await rejectCampaignApi(campaign.id, reason.trim());
        break;
      case "revert":
        await revertCampaignApi(campaign.id, reason.trim());
        break;
      case "cancel":
        await cancelCampaignApi(campaign.id, reason.trim());
        break;
      case "delete":
        await deleteCampaignApi(campaign.id);
        router.push("/campaigns");
        return;
    }
  }, [campaign, action, reason, router]);

  return (
      <AppShell
        title={campaign ? campaign.code : "Campaign"}
        breadcrumb="Workspace / Campaigns / Detail"
      >
        <div className="space-y-6 pb-12">
          {isLoading ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-[#E3E1F1] bg-white py-20">
              <LoaderIcon size={24} className="animate-spin text-[#6D4FD3]" />
              <p className="mt-2 text-xs text-[#5B607A]">Loading campaign…</p>
            </div>
          ) : error ? (
            <InlineAlert tone="error" title="Could not load campaign">
              {error.message}
            </InlineAlert>
          ) : !campaign || !permissions ? (
            <InlineAlert tone="error" title="Campaign not found">
              The campaign may have been removed or you no longer have access.
            </InlineAlert>
          ) : (
            <>
              <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                      {campaign.title}
                    </h1>
                    <Badge
                      variant={
                        CAMPAIGN_STATUS_BADGE_VARIANT[campaign.status] ||
                        "neutral"
                      }
                    >
                      {campaign.status_display || campaign.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-sm text-[#5B607A]">
                    {campaign.code} · {campaign.category_display} · created by{" "}
                    {campaign.created_by_name || "—"} on{" "}
                    {formatDateTime(campaign.created_at)}
                  </p>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Link
                    href={`/ai-studio?campaign=${campaign.id}`}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E9E2FB] bg-[#F5F3FF] px-4 py-2.5 text-sm font-semibold text-[#6D4FD3] transition-colors hover:bg-[#E9E2FB]"
                  >
                    <SparklesIcon size={16} />
                    {studioText.open}
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      refresh();
                      refreshHistory();
                    }}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
                  >
                    <RefreshIcon size={16} strokeWidth={2.4} />
                    Refresh
                  </button>
                  {permissions.canEdit && (
                    <Link
                      href={`/campaigns/${campaign.id}/edit`}
                      className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
                    >
                      Edit
                    </Link>
                  )}
                </div>
              </div>

              {serverError && (
                <InlineAlert tone="error" title="Action could not be completed">
                  {serverError}
                </InlineAlert>
              )}

              {campaign.status_reason && (
                <InlineAlert tone="info" title="Latest status reason">
                  {campaign.status_reason}
                </InlineAlert>
              )}

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-md border border-[#E3E1F1] bg-white p-4">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Live audience
                  </p>
                  <p className="mt-1 flex items-center gap-2 text-2xl font-bold text-[#0F1222]">
                    <UsersIcon size={18} className="text-[#6D4FD3]" />
                    {campaign.segment_live_count ?? "—"}
                  </p>
                  <p className="mt-1 text-[11px] text-[#5B607A]">
                    Active, consented, non-opted-out members
                  </p>
                </div>
                <div className="rounded-md border border-[#E3E1F1] bg-white p-4">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Approval snapshot
                  </p>
                  <p className="mt-1 text-2xl font-bold text-[#0F1222]">
                    {campaign.audience_count_snapshot ?? "—"}
                  </p>
                  <p className="mt-1 text-[11px] text-[#5B607A]">
                    {campaign.approved_at
                      ? `Captured ${formatDateTime(campaign.approved_at)}`
                      : "Captured when approved"}
                  </p>
                </div>
                <div className="rounded-md border border-[#E3E1F1] bg-white p-4">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
                    Message templates
                  </p>
                  <p className="mt-1 flex items-center gap-2 text-2xl font-bold text-[#0F1222]">
                    <FileTextIcon size={18} className="text-[#6D4FD3]" />
                    {campaign.linked_templates.length}
                  </p>
                  <p className="mt-1 text-[11px] text-[#5B607A]">
                    {campaign.linked_templates.length > 0
                      ? "Linked for this campaign"
                      : "At least one is required to submit"}
                  </p>
                </div>
              </div>

              {campaign.status === "APPROVED" && campaign.approval_summary && !campaign.approval_summary.ready && (
                <InlineAlert tone="info" title="Distribution needs a fresh approval">
                  Revert to draft and resolve the copy or audience issues before submitting for approval again.
                  Previous runs stay available in Delivery.
                </InlineAlert>
              )}

              <nav aria-label="Campaign sections" className="flex flex-wrap border-b border-[#E3E1F1]">
                {CAMPAIGN_TABS.map(([value, label]) => <button key={value} type="button" onClick={() => setActiveTab(value)}
                  aria-pressed={activeTab === value} className={`flex items-center gap-1.5 border-b-2 px-3 py-2.5 text-sm font-semibold transition-colors sm:px-4 ${
                    activeTab === value ? "border-[#6D4FD3] text-[#6D4FD3]" : "border-transparent text-[#5B607A] hover:text-[#0F1222]"
                  }`}>
                  {value === "ai" && <SparklesIcon size={15} />}{label}
                  {value === "templates" && <span className="rounded-full bg-[#F4F3FB] px-2 py-0.5 text-xs font-medium text-[#6D4FD3]">{campaign.linked_templates.length}</span>}
                </button>)}
              </nav>

              {activeTab === "overview" ? (
                <>
                  {campaign.status === "DRAFT" && (
                    <div className="flex flex-col gap-3 rounded-lg border border-[#E3E1F1] bg-gradient-to-r from-[#F4F3FB] via-[#F4F3FB]/50 to-white p-4 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#6D4FD3] text-white">
                          <SparklesIcon size={18} />
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-[#0F1222]">
                            Drafting campaign messaging?
                          </p>
                          <p className="text-xs text-[#5B607A]">
                            Use SANDESH AI to synthesize channel-tailored copy for Email, SMS, and WhatsApp.
                          </p>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setActiveTab("ai")}
                        className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-[#6D4FD3] px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-[#5B3FBD]"
                      >
                        <SparklesIcon size={14} />
                        Generate with AI
                      </button>
                    </div>
                  )}

                  <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
                    <div className="border-b border-[#E3E1F1]/70 p-5">
                      <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
                        Campaign information
                      </h2>
                    </div>
                    <dl className="grid gap-5 p-5 sm:grid-cols-2 lg:grid-cols-3">
                      <DetailRow label="Campaign code">{campaign.code}</DetailRow>
                      <DetailRow label="Status">
                        {campaign.status_display || campaign.status}
                      </DetailRow>
                      <DetailRow label="Category">
                        {campaign.category_display}
                      </DetailRow>
                      <DetailRow label="Target segment">
                        {campaign.segment_name}
                      </DetailRow>
                      <DetailRow label="Start">
                        {formatDateTime(campaign.start_at)}
                      </DetailRow>
                      <DetailRow label="End">
                        {formatDateTime(campaign.end_at)}
                      </DetailRow>
                      <DetailRow label="Submitted">
                        {formatDateTime(campaign.submitted_at)}
                      </DetailRow>
                      <DetailRow label="Approved by">
                        {campaign.approved_by_name}
                      </DetailRow>
                      <DetailRow label="Approved at">
                        {formatDateTime(campaign.approved_at)}
                      </DetailRow>
                      <DetailRow label="Created by">
                        {campaign.created_by_name}
                      </DetailRow>
                      <DetailRow label="Last updated">
                        {formatDateTime(campaign.updated_at)}
                      </DetailRow>
                      <DetailRow label="Description">
                        <span className="whitespace-pre-line">
                          {campaign.description || "—"}
                        </span>
                      </DetailRow>
                      <div className="sm:col-span-2 lg:col-span-3">
                        <DetailRow label="Objectives">
                          <span className="whitespace-pre-line">
                            {campaign.objectives || "—"}
                          </span>
                        </DetailRow>
                      </div>
                    </dl>
                  </div>

                  <div className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
                    <div className="border-b border-[#E3E1F1]/70 p-5">
                      <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
                        Status timeline
                      </h2>
                      <p className="mt-1 text-xs text-[#5B607A]">
                        Every transition is recorded with actor, action, reason and
                        timestamp (IST).
                      </p>
                    </div>
                    {historyLoading && logs.length === 0 ? (
                      <div className="flex items-center justify-center gap-2 p-8 text-xs text-[#5B607A]">
                        <LoaderIcon size={16} className="animate-spin" />
                        Loading timeline…
                      </div>
                    ) : logs.length === 0 ? (
                      <p className="p-5 text-sm text-[#5B607A]">
                        No status changes recorded yet.
                      </p>
                    ) : (
                      <ol className="divide-y divide-[#E3E1F1]/60">
                        {logs.map((log) => (
                          <li
                            key={log.id}
                            className="flex flex-col gap-1 p-4 sm:flex-row sm:items-start sm:justify-between sm:px-5"
                          >
                            <div>
                              <p className="text-sm font-semibold text-[#0F1222]">
                                {log.action}
                              </p>
                              <p className="text-[11px] text-[#5B607A]">
                                {log.actor_name || "System"} ·{" "}
                                {log.from_status || "new"} → {log.to_status}
                              </p>
                              {log.note && (
                                <p className="mt-1 text-xs text-[#5B607A]">
                                  Reason: {log.note}
                                </p>
                              )}
                            </div>
                            <span className="shrink-0 text-[11px] text-[#5B607A]">
                              {formatDateTime(log.created_at)}
                            </span>
                          </li>
                        ))}
                      </ol>
                    )}
                  </div>
                </>
              ) : activeTab === "templates" ? (
                <CampaignTemplatesTab
                  campaign={campaign}
                  canEditCopy={permissions.canEditCopy}
                  canManage={Boolean(user && hasPermission(user, "campaigns.manage"))}
                  onRefresh={() => {
                    refresh();
                    refreshHistory();
                  }}
                />
              ) : activeTab === "distribution" ? (
                <CampaignDistributionTab key={campaign.id} campaign={campaign} onScheduled={runId => setActiveTab("delivery", runId)} />
              ) : activeTab === "delivery" ? (
                <CampaignDeliveryTab key={campaign.id} campaignId={campaign.id} selectedRun={selectedRun}
                  onSelectRun={runId => setActiveTab("delivery", runId)} languages={campaign.linked_templates.map(copy => copy.language)} />
              ) : activeTab === "engagement" ? (
                <CampaignEngagementTab key={campaign.id} campaignId={campaign.id} runId={selectedRun}
                  onSelectRun={runId => setActiveTab("engagement", runId)} />
              ) : activeTab === "integrations" ? (
                <CampaignIntegrationsTab key={campaign.id} campaignId={campaign.id} />
              ) : (
                <CampaignAiPanel
                  campaign={campaign}
                />
              )}

              <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#E3E1F1] bg-white p-4 shadow-xs">
                {permissions.canSubmit &&
                  (campaign.linked_templates.length > 0 ? (
                    <Can permission="campaigns.create">
                      <button
                        type="button"
                        onClick={() => openAction("submit")}
                        className="inline-flex items-center gap-2 rounded-md bg-[#6D4FD3] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#5B3FBD]"
                      >
                        <CheckCircleIcon size={16} strokeWidth={2.4} />
                        Submit for approval
                      </button>
                    </Can>
                  ) : (
                    <p className="text-xs font-medium text-amber-700">
                      {TEMPLATE_REQUIRED_MESSAGE}
                    </p>
                  ))}

                {permissions.canApprove && (
                  <button
                    type="button"
                    onClick={() => openAction("approve")}
                    className="inline-flex items-center gap-2 rounded-md bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-emerald-700"
                  >
                    <CheckCircleIcon size={16} strokeWidth={2.4} />
                    Approve campaign
                  </button>
                )}

                {permissions.canReject && (
                  <button
                    type="button"
                    onClick={() => openAction("reject")}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-rose-600 transition-colors hover:bg-rose-50"
                  >
                    <XCircleIcon size={16} strokeWidth={2.4} />
                    Reject
                  </button>
                )}

                {permissions.canRevert && (
                  <button
                    type="button"
                    onClick={() => openAction("revert")}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
                  >
                    Revert to draft
                  </button>
                )}

                {permissions.canCancel && (
                  <button
                    type="button"
                    onClick={() => openAction("cancel")}
                    className="inline-flex items-center gap-2 rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-rose-600 transition-colors hover:bg-rose-50"
                  >
                    <XCircleIcon size={16} strokeWidth={2.4} />
                    Cancel campaign
                  </button>
                )}

                {permissions.canDelete && (
                  <button
                    type="button"
                    onClick={() => openAction("delete")}
                    className="ml-auto text-xs font-semibold text-[#5B607A] underline underline-offset-4 transition-colors hover:text-rose-600"
                  >
                    Delete campaign
                  </button>
                )}
              </div>

              {action === "submit" && (
                <ConfirmActionDialog
                  title="Submit for approval?"
                  description="The campaign will move to Pending Approval for a manager to check the included copy."
                  confirmLabel="Submit"
                  onClose={() => setAction(null)}
                  onConfirm={runAction}
                  onSuccess={afterAction}
                />
              )}

              {action === "approve" && permissions.canApprove && (
                <ConfirmActionDialog
                  title="Approve campaign?"
                  description="Approve and freeze every included message and translation for distribution."
                  confirmLabel="Approve campaign"
                  size="lg"
                  onClose={() => setAction(null)}
                  onConfirm={runAction}
                  onSuccess={() => { afterAction(); setActiveTab("distribution"); }}
                ><ApprovalCopy campaign={campaign} /></ConfirmActionDialog>
              )}

              {action === "delete" && (
                <ConfirmActionDialog
                  title="Delete campaign permanently?"
                  description="This permanently removes the campaign, its runs and engagement history. Shared templates and audience records are kept. Cancel scheduled work and let active sends finish first."
                  confirmLabel="Delete"
                  variant="danger"
                  onClose={() => setAction(null)}
                  onConfirm={runAction}
                  onSuccess={afterAction}
                />
              )}

              {action &&
                (action === "reject" ||
                  action === "revert" ||
                  action === "cancel") && (
                  <ConfirmActionDialog
                    title={REASON_ACTIONS[action].title}
                    description={REASON_ACTIONS[action].description}
                    confirmLabel={REASON_ACTIONS[action].label}
                    variant={REASON_ACTIONS[action].variant}
                    onClose={() => setAction(null)}
                    onConfirm={runAction}
                    onSuccess={afterAction}
                    validate={() =>
                      reason.trim() ? null : "A reason is required."
                    }
                  >
                    <label
                      htmlFor="campaign-reason"
                      className="block text-xs font-semibold text-[#0F1222]"
                    >
                      Reason
                    </label>
                    <textarea
                      id="campaign-reason"
                      value={reason}
                      onChange={(event) => setReason(event.target.value)}
                      rows={3}
                      placeholder="Explain why this action is needed…"
                      className="mt-1.5 w-full rounded-xl border border-[#E3E1F1] bg-white px-3.5 py-2.5 text-sm text-[#0F1222] placeholder:text-[#9EA2B8] focus:border-[#6D4FD3] focus:outline-none focus:ring-2 focus:ring-[#6D4FD3]/20"
                    />
                  </ConfirmActionDialog>
                )}
            </>
          )}
        </div>
      </AppShell>
  );
}
