import React, { useState } from "react";
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MultiSelect } from "./multi-select";
import { SegmentPreviewPanel } from "./segment-preview-panel";

function Harness() {
  const [value, setValue] = useState<string[]>([]);
  return (
    <MultiSelect
      label="Languages"
      value={value}
      onChange={setValue}
      options={[
        { value: "en", label: "English" },
        { value: "hi", label: "Hindi" },
      ]}
      // Remount-free interaction: the regression was the input blur closing
      // the dropdown before the option click was handled.
    />
  );
}

describe("MultiSelect", () => {
  it("selects an option on click and renders it as a pill", () => {
    render(<Harness />);

    fireEvent.focus(screen.getByLabelText("Languages"));
    fireEvent.click(screen.getByRole("button", { name: "English" }));

    expect(screen.getByText("English")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Remove English" })
    ).toBeInTheDocument();
  });

  it("selects multiple options without closing the dropdown", () => {
    render(<Harness />);

    fireEvent.focus(screen.getByLabelText("Languages"));
    fireEvent.click(screen.getByRole("button", { name: "English" }));
    fireEvent.click(screen.getByRole("button", { name: "Hindi" }));

    expect(
      screen.getByRole("button", { name: "Remove English" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Remove Hindi" })
    ).toBeInTheDocument();
  });

  it("removes a selected pill", () => {
    render(<Harness />);

    fireEvent.focus(screen.getByLabelText("Languages"));
    fireEvent.click(screen.getByRole("button", { name: "English" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove English" }));

    expect(
      screen.queryByRole("button", { name: "Remove English" })
    ).not.toBeInTheDocument();
  });
});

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
      <SegmentPreviewPanel
        preview={{
          count: 0,
          by_language: [],
          by_state: [],
          reach_by_channel: { email: 0, sms: 0, whatsapp: 0 },
        }}
        isLoading={false}
      />
    );
    expect(
      screen.getByText(
        /Counts include only active, consented, non-opted-out recipients/
      )
    ).toBeInTheDocument();
  });
});
