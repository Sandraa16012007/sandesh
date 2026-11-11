import React from "react";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { SegmentPreviewPanel } from "./segment-preview-panel";

describe("SegmentPreviewPanel", () => {
  it("renders the live count and channel reach counts", () => {
    render(
      <SegmentPreviewPanel
        preview={{
          count: 312,
          by_language: [
            { code: "hi", name: "Hindi", count: 140 },
            { code: "en", name: "English", count: 120 },
          ],
          by_state: [{ id: 14, name: "Maharashtra", count: 210 }],
          reach_by_channel: { email: 250, sms: 300, whatsapp: 290 },
        }}
        isLoading={false}
      />
    );

    expect(screen.getByText("Matching recipients")).toBeInTheDocument();
    expect(screen.getByText("312")).toBeInTheDocument();
    expect(screen.getByText("Email")).toBeInTheDocument();
    expect(screen.getByText("250")).toBeInTheDocument();
    expect(screen.getByText("SMS")).toBeInTheDocument();
    expect(screen.getByText("300")).toBeInTheDocument();
    expect(screen.getByText("WhatsApp")).toBeInTheDocument();
    expect(screen.getByText("290")).toBeInTheDocument();
    expect(screen.getByText("By language")).toBeInTheDocument();
    expect(screen.getByText("Hindi")).toBeInTheDocument();
    expect(screen.getByText("By state")).toBeInTheDocument();
    expect(screen.getByText("Maharashtra")).toBeInTheDocument();
  });

  it("shows a loading state without crashing", () => {
    render(<SegmentPreviewPanel preview={null} isLoading={true} />);
    expect(screen.getByText("Live preview")).toBeInTheDocument();
  });

  it("renders the eligibility note", () => {
    render(
      <SegmentPreviewPanel preview={{ count: 0, by_language: [], by_state: [], reach_by_channel: { email: 0, sms: 0, whatsapp: 0 } }} isLoading={false} />
    );
    expect(
      screen.getByText(
        /Counts include only active, consented, non-opted-out recipients/
      )
    ).toBeInTheDocument();
  });
});
