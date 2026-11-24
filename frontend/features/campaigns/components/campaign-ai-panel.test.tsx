import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { CampaignAiPanel } from "./campaign-ai-panel";
import { Campaign } from "@/types/campaigns";
import * as campaignsApi from "@/api/campaigns";

const mockCampaign: Campaign = {
  id: 1,
  code: "CMP-2026-00001",
  title: "Polio Immunization Drive",
  description: "Annual child immunization campaign across Pune district.",
  category: "HEALTH_AWARENESS",
  category_display: "Health Awareness",
  objectives: "Ensure zero children miss the polio drops this Sunday.",
  segment: 1,
  segment_name: "Parents with infants",
  segment_live_count: 5000,
  start_at: "2026-12-01T09:00:00Z",
  end_at: "2026-12-01T17:00:00Z",
  status: "DRAFT",
  status_display: "Draft",
  status_reason: "",
  created_by: 1,
  created_by_name: "Comms Officer",
  created_at: "2026-11-20T10:00:00Z",
  updated_at: "2026-11-20T10:00:00Z",
  submitted_at: null,
  approved_at: null,
  approved_by: null,
  approved_by_name: null,
  audience_count_snapshot: null,
  template_snapshot_status: "not_applicable",
  status_logs: [],
  linked_templates: [],
};

const mockAiResponse = {
  campaign_title: "Polio Immunization Drive 2026",
  subject: "Important Health Notice: Free Polio Camp this Sunday",
  content: "Dear {{recipient_name}},\n\nThe {{department}} invites all residents of {{district}} to attend the free Polio Camp.",
  variants: [
    {
      channel: "EMAIL" as const,
      subject: "Important Health Notice",
      content: "Dear {{recipient_name}}, full details on polio camp.",
      char_count: 45,
    },
    {
      channel: "SMS" as const,
      subject: null,
      content: "SANDESH Alert: Free Polio drops camp this Sun in {{district}}. -{{department}}",
      char_count: 77,
    },
    {
      channel: "WHATSAPP" as const,
      subject: null,
      content: "📢 *Polio Camp Announcement*\n\nHello {{recipient_name}}, free camp this Sunday in {{district}}.",
      char_count: 90,
    },
  ],
  placeholders: ["department", "district", "recipient_name"],
  category: "HEALTH_AWARENESS",
  estimated_reading_time_seconds: 20,
  provider: "mock",
  model: "sandesh-mock-engine-v1",
  metadata: { mock: true },
};

describe("CampaignAiPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders draft instructions and triggers generation", async () => {
    const generateSpy = vi
      .spyOn(campaignsApi, "generateCampaignContentApi")
      .mockResolvedValueOnce(mockAiResponse);

    render(<CampaignAiPanel campaign={mockCampaign} canEdit={true} />);

    expect(screen.getByText("Generate Campaign Copy with AI")).toBeDefined();
    expect(screen.getByText("Generate Campaign Copy")).toBeDefined();

    // Fill in custom instruction
    const textarea = screen.getByPlaceholderText(/Focus on elderly residents/i);
    fireEvent.change(textarea, { target: { value: "Focus on community health centers" } });

    // Click Generate
    const generateBtn = screen.getByText("Generate Campaign Copy");
    fireEvent.click(generateBtn);

    await waitFor(() => {
      expect(generateSpy).toHaveBeenCalledWith(1, {
        instructions: "Focus on community health centers",
        action_type: "generate",
        channels: ["EMAIL", "SMS", "WHATSAPP"],
        tone: "informative",
      });
    });

    // Verify structured response rendered
    await waitFor(() => {
      expect(screen.getByText("Master Campaign Message (Editable)")).toBeDefined();
      expect(screen.getByDisplayValue("Important Health Notice: Free Polio Camp this Sunday")).toBeDefined();
      expect(screen.getByText("{{recipient_name}}")).toBeDefined();
      expect(screen.getByText("{{district}}")).toBeDefined();
      expect(screen.getByText("Shorten")).toBeDefined();
      expect(screen.getByText("Expand")).toBeDefined();
    });
  });

  it("handles 429 rate limit errors with retry-after message", async () => {
    const rateLimitError = {
      response: {
        status: 429,
        headers: { "retry-after": "45" },
        data: {
          error: {
            code: "throttled",
            message: "Rate limit exceeded. Try again in 45 seconds.",
          },
        },
      },
    };

    vi.spyOn(campaignsApi, "generateCampaignContentApi").mockRejectedValueOnce(rateLimitError);

    render(<CampaignAiPanel campaign={mockCampaign} canEdit={true} />);

    const generateBtn = screen.getByText("Generate Campaign Copy");
    fireEvent.click(generateBtn);

    await waitFor(() => {
      expect(screen.getByText(/Rate limit exceeded.*45 seconds/i)).toBeDefined();
    });
  });

  it("renders read-only notice if campaign is not in draft status", () => {
    const nonDraftCampaign = { ...mockCampaign, status: "APPROVED" as const };
    render(<CampaignAiPanel campaign={nonDraftCampaign} canEdit={false} />);

    expect(screen.getByText("Read-only: Campaign not in Draft")).toBeDefined();
  });
});
