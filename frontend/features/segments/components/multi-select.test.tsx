import React, { useState } from "react";
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MultiSelect } from "./multi-select";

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
