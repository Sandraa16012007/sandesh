import { describe, expect, it } from "vitest";
import { getCampaignActions } from "./actions";

const creator = { id: 7, permissions: ["campaigns.view", "campaigns.create"] };
const manager = {
  id: 9,
  permissions: ["campaigns.view", "campaigns.create", "campaigns.manage"],
};
const reader = { id: 10, permissions: ["campaigns.view"] };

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
    expect(other.canEdit).toBe(false);
    expect(other.canSubmit).toBe(false);
    expect(other.canDelete).toBe(false);
  });

  it("lets a manager act on any draft and manage approval states", () => {
    expect(
      getCampaignActions({ status: "DRAFT", created_by: 7 }, manager).canEdit
    ).toBe(true);

    const pending = getCampaignActions(
      { status: "PENDING_APPROVAL", created_by: 7 },
      manager
    );
    expect(pending.canApprove).toBe(true);
    expect(pending.canReject).toBe(true);
    expect(pending.canCancel).toBe(true);
    expect(pending.canEdit).toBe(false);

    expect(
      getCampaignActions({ status: "APPROVED", created_by: 7 }, manager)
        .canRevert
    ).toBe(true);
  });

  it("allows managers to restore or delete a cancelled campaign", () => {
    expect(
      getCampaignActions({ status: "DRAFT", created_by: 10 }, reader).canEdit
    ).toBe(false);

    const cancelled = getCampaignActions(
      { status: "CANCELLED", created_by: 7 },
      manager
    );
    expect(cancelled).toMatchObject({ canDelete: true, canRevert: true, canApprove: false, canSubmit: false });
  });

  it("grants no actions to anonymous users", () => {
    expect(
      getCampaignActions({ status: "DRAFT", created_by: 7 }, null).canEdit
    ).toBe(false);
  });
});
