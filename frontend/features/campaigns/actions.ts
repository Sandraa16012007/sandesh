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
  user: { id: number; role?: string | null; permissions?: string[] } | null
): CampaignActionFlags {
  const isOwner = Boolean(user && campaign.created_by === user.id);
  const isAdmin = user?.role === "ADMIN";
  const manager = Boolean(user && hasPermission(user, "campaigns.manage"));
  const author = Boolean(user && hasPermission(user, "campaigns.create"));
  const canAuthorDraft = campaign.status === "DRAFT" && (manager || author);

  return {
    canEdit: canAuthorDraft,
    canEditCopy: (campaign.status === "DRAFT" || campaign.status === "PENDING_APPROVAL") && (manager || author),
    canSubmit: campaign.status === "DRAFT" && (manager || (isOwner && author)),
    canDelete: manager || (campaign.status === "DRAFT" && isOwner && author),
    canApprove: campaign.status === "PENDING_APPROVAL" && isAdmin,
    canReject: campaign.status === "PENDING_APPROVAL" && isAdmin,
    canRevert: (campaign.status === "APPROVED" || campaign.status === "CANCELLED") && isAdmin,
    canCancel:
      ["DRAFT", "PENDING_APPROVAL", "APPROVED"].includes(campaign.status) &&
      isAdmin,
  };
}
