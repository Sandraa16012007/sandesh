import { describe, expect, it } from "vitest";
import { getCampaignActions } from "./actions";

const creator = { id: 7, role: "COMMUNICATION_TEAM", permissions: ["campaigns.view", "campaigns.create"] };
const manager = {
  id: 9,
  role: "CAMPAIGN_MANAGER",
  permissions: ["campaigns.view", "campaigns.create", "campaigns.manage"],
};
const admin = {
  id: 1,
  role: "ADMIN",
  permissions: ["campaigns.view", "campaigns.create", "campaigns.manage"],
};
const reader = { id: 10, role: "COMMUNICATION_TEAM", permissions: ["campaigns.view"] };

describe("getCampaignActions", () => {
  it("lets a creator edit, submit and delete their own draft only", () => {
    const own = getCampaignActions(
      { status: "DRAFT", created_by: 7 },
      creator
    );
    expect(own.canEdit).toBe(true);
    expect(own.canSubmit).toBe(true);
    expect(own.canDelete).toBe(true);
    expect(own.canApprove).toBe(false);
    expect(own.canCancel).toBe(false);

    const other = getCampaignActions(
      { status: "DRAFT", created_by: 99 },
      creator
    );
    expect(other.canEdit).toBe(true);
    expect(other.canEditCopy).toBe(true);
    expect(other.canSubmit).toBe(false);
    expect(other.canDelete).toBe(false);
  });

  it("lets a manager act on any draft, while only admin can manage approval states", () => {
    expect(
      getCampaignActions({ status: "DRAFT", created_by: 7 }, manager).canEdit
    ).toBe(true);

    const pendingMgr = getCampaignActions(
      { status: "PENDING_APPROVAL", created_by: 7 },
      manager
    );
    expect(pendingMgr.canApprove).toBe(false);
    expect(pendingMgr.canReject).toBe(false);
    expect(pendingMgr.canCancel).toBe(false);
    expect(pendingMgr.canEdit).toBe(false);

    const pendingAdmin = getCampaignActions(
      { status: "PENDING_APPROVAL", created_by: 7 },
      admin
    );
    expect(pendingAdmin.canApprove).toBe(true);
    expect(pendingAdmin.canReject).toBe(true);
    expect(pendingAdmin.canCancel).toBe(true);

    expect(
      getCampaignActions({ status: "APPROVED", created_by: 7 }, manager)
        .canRevert
    ).toBe(false);
    expect(
      getCampaignActions({ status: "APPROVED", created_by: 7 }, admin)
        .canRevert
    ).toBe(true);
  });

  it("allows admins to restore and managers/admins to delete a cancelled campaign", () => {
    expect(
      getCampaignActions({ status: "DRAFT", created_by: 10 }, reader).canEdit
    ).toBe(false);

    const cancelledMgr = getCampaignActions(
      { status: "CANCELLED", created_by: 7 },
      manager
    );
    expect(cancelledMgr).toMatchObject({ canDelete: true, canRevert: false, canApprove: false, canSubmit: false });

    const cancelledAdmin = getCampaignActions(
      { status: "CANCELLED", created_by: 7 },
      admin
    );
    expect(cancelledAdmin).toMatchObject({ canDelete: true, canRevert: true, canApprove: false, canSubmit: false });
  });

  it("grants no actions to anonymous users", () => {
    expect(
      getCampaignActions({ status: "DRAFT", created_by: 7 }, null).canEdit
    ).toBe(false);
  });
});
