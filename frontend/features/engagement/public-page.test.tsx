import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { EngagementPage } from "./public-page";

const token = "A".repeat(24);
const initial = { has_destination: true, feedback_submitted: false, participation_confirmed: false,
  unsubscribe_processed: false, unsubscribed: false };
const response = (data: object) => new Response(JSON.stringify(data), { status: 200 });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

it("reads saved state and keeps feedback and participation separate", async () => {
  window.history.replaceState(null, "", `/engage/feedback#${token}`);
  const status = { ...initial };
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith("/status")) return response(status);
    if (url.endsWith("/feedback")) status.feedback_submitted = true;
    return response({ recorded: false });
  });
  vi.stubGlobal("fetch", fetch);
  render(<EngagementPage view="feedback" />);
  expect(await screen.findByLabelText("Rating")).toBeInTheDocument();
  expect(window.location.hash).toBe("");
  expect(fetch).toHaveBeenCalledTimes(1);
  fireEvent.change(screen.getByLabelText("Rating"), { target: { value: "5" } });
  fireEvent.click(screen.getByRole("button", { name: "Submit feedback" }));
  await waitFor(() => expect(screen.getByText("Feedback was already submitted for this message.")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Confirm participation" })).toBeEnabled();
  expect(fetch.mock.calls.map(([url]) => url.split("/").at(-1))).toEqual(["status", "feedback"]);
});

it("requires an explicit unsubscribe confirmation and shows prior opt-out", async () => {
  window.history.replaceState(null, "", `/engage/unsubscribe#${token}`);
  const status = { ...initial };
  const fetch = vi.fn(async (url: string, options: RequestInit) => {
    if (url.endsWith("/status")) return response(status);
    expect(JSON.parse(String(options.body))).toEqual({ token, confirm: true });
    status.unsubscribed = true;
    return response({ recorded: true });
  });
  vi.stubGlobal("fetch", fetch);
  render(<EngagementPage view="unsubscribe" />);
  const button = await screen.findByRole("button", { name: "Confirm unsubscribe" });
  expect(fetch).toHaveBeenCalledTimes(1);
  fireEvent.click(button);
  expect(await screen.findByText("You have unsubscribed.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Confirm unsubscribe" })).not.toBeInTheDocument();
});

it("shows invalid or expired links and offers no action", async () => {
  window.history.replaceState(null, "", `/engage/unsubscribe#${token}`);
  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 404 })));
  render(<EngagementPage view="unsubscribe" />);
  expect(await screen.findByRole("alert")).toHaveTextContent("invalid, expired, or revoked");
  expect(screen.queryByRole("button", { name: "Confirm unsubscribe" })).not.toBeInTheDocument();
});
