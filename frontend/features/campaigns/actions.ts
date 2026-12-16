import { hasPermission } from "@/lib/permissions";
import type { Campaign } from "@/types/campaigns";

export interface CampaignActionFlags {
  canEdit: boolean;
  canEditCopy: boolean;
  canSubmit: boolean;
  canDelete: boolean;
  canApprove: boolean;
  canReject: boolean;
  canRevert: boolean;
  canCancel: boolean;
}

/**
 * Role/ownership matrix for campaign actions (PRD 6.3).
 *
 * Creators may edit, submit and delete their own drafts. Managers may act on
 * any campaign, and are the only role allowed to approve, reject, revert or
 * cancel. The backend enforces the same rules; this only drives visibility.
 */
export function getCampaignActions(
  campaign: Pick<Campaign, "status" | "created_by">,
  user: { id: number; permissions?: string[] } | null
): CampaignActionFlags {
  const isOwner = Boolean(user && campaign.created_by === user.id);
  const manager = Boolean(user && hasPermission(user, "campaigns.manage"));
  const creator =
    isOwner && Boolean(user && hasPermission(user, "campaigns.create"));
  const canDraftAction = campaign.status === "DRAFT" && (manager || creator);

  return {
    canEdit: canDraftAction,
    canEditCopy: (campaign.status === "DRAFT" || campaign.status === "PENDING_APPROVAL") && (manager || creator),
    canSubmit: canDraftAction,
    canDelete: manager || canDraftAction,
    canApprove: campaign.status === "PENDING_APPROVAL" && manager,
    canReject: campaign.status === "PENDING_APPROVAL" && manager,
    canRevert: (campaign.status === "APPROVED" || campaign.status === "CANCELLED") && manager,
    canCancel:
      ["DRAFT", "PENDING_APPROVAL", "APPROVED"].includes(campaign.status) &&
      manager,
  };
}
