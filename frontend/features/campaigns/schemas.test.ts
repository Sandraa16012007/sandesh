import { describe, expect, it } from "vitest";
import { campaignFormSchema } from "./schemas";

const valid = {
  title: "Clean Water Drive",
  description: "Awareness",
  category: "HEALTH_AWARENESS" as const,
  objectives: "Reach 80% of villages",
  segment: "12",
  start_at: "2026-12-01T10:00",
  end_at: "2026-12-05T10:00",
};

describe("campaignFormSchema", () => {
  it("accepts a valid draft payload", () => {
    expect(campaignFormSchema.safeParse(valid).success).toBe(true);
  });

  it("requires a title", () => {
    const result = campaignFormSchema.safeParse({ ...valid, title: "   " });
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(result.error.issues[0]?.message).toBe(
        "Campaign title is required."
      );
    }
  });

  it("requires a target segment", () => {
    const result = campaignFormSchema.safeParse({ ...valid, segment: "" });
    expect(result.success).toBe(false);
  });

  it("rejects an end before the start", () => {
    const result = campaignFormSchema.safeParse({
      ...valid,
      start_at: "2026-12-05T10:00",
      end_at: "2026-12-01T10:00",
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(
        result.error.issues.some(
          (issue) =>
            issue.message === "End date/time must be after start date/time."
        )
      ).toBe(true);
    }
  });

  it("allows an empty schedule for a draft", () => {
    expect(
      campaignFormSchema.safeParse({ ...valid, start_at: "", end_at: "" }).success
    ).toBe(true);
  });
});
