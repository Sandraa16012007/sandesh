import React from "react";
import { configureStore } from "@reduxjs/toolkit";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useParams, useSearchParams } from "next/navigation";
import { Provider } from "react-redux";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "@/api/distribution";
import { getCampaignApi, listCampaignHistoryApi } from "@/api/campaigns";
import auth, { clearAuth, setAccessToken, setAuthTokens } from "@/features/auth/authSlice";
import { store } from "@/lib/store";
import type { Campaign } from "@/types/campaigns";
import type { DistributionDelivery, DistributionRunDetail, Readiness } from "@/types/distribution";
import { CampaignDeliveryTab } from "./campaign-delivery-tab";
import { CampaignEngagementTab } from "./campaign-engagement-tab";
import { CampaignDistributionTab } from "./campaign-distribution-tab";
import { CampaignIntegrationsTab } from "./campaign-integrations-tab";
import CampaignDetailPage from "../pages/detail";

vi.mock("@/api/distribution");
vi.mock("@/api/campaigns");
vi.mock("@/components/layout/app-shell", () => ({ AppShell: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
const mockApi = vi.mocked(api);
const date = "2026-12-14T10:15:00Z";
const approvalSummary: Campaign["approval_summary"] = { ready: true, copy_revision: "fixture", issues: [], gaps: [], copies: [
    { template_id: 5, channel: "ANY", language: "en", subject: "Library hours", body: "Frozen library notice.", usable: true },
    { template_id: 5, channel: "ANY", language: "hi", subject: "पुस्तकालय का समय", body: "शनिवार को खुलेगा।", usable: true },
  ] };
const campaign = {
  id: 7, status: "APPROVED", template_snapshot_status: "captured", approved_at: date,
  approval_summary: approvalSummary,
  linked_templates: [{ template_id: 5, language: "en", language_name: "English", is_default: true,
    snapshot_at: date, channel_hint: "SMS", channel_hint_snapshot: "ANY", subject_snapshot: "Library hours", content_snapshot: "Frozen library notice." }],
} as Campaign;
const readiness: Readiness = {
  EMAIL: { provider: "mailpit", mode: "local", ready: true, reason_code: "", live_daily_cap: null, allowlist_configured: null },
  SMS: { provider: "mock", mode: "local", ready: true, reason_code: "", live_daily_cap: null, allowlist_configured: null },
  WHATSAPP: { provider: "mock", mode: "local", ready: true, reason_code: "", live_daily_cap: null, allowlist_configured: null },
  PUSH: { provider: "mock", mode: "local", ready: true, reason_code: "", live_daily_cap: null, allowlist_configured: null },
};
const run: DistributionRunDetail = {
  id: 31, schedule_id: 16, ordinal: 1, channels: ["EMAIL", "SMS"], scheduled_at: date, status: "ACTIVE", reason_code: "",
  membership_resolved_at: date, membership_count: 5, finished_at: null,
  delivery_totals: { ACCEPTED: 8, DELIVERED: 6, SIMULATED: 3, UNKNOWN: 1 }, schedule_cancellable: true,
};
const baseRow: DistributionDelivery = {
  id: 71, channel: "SMS", status: "SIMULATED", reason_code: "", preferred_language: "ta", selected_language: "en", selection: "DEFAULT",
  sms_encoding: "GSM-7", sms_segments: 1, attempt_count: 1, attempts: [], created_at: date, updated_at: date,
  accepted_at: null, delivered_at: null, next_attempt_at: null, retry_available: false,
};

function mount(children: React.ReactNode, role: "CAMPAIGN_MANAGER" | "ADMIN" | "COMMUNICATION_TEAM" = "CAMPAIGN_MANAGER") {
  store.dispatch(setAuthTokens({ accessToken: "fixture", user: { id: 8, email: "fixture@example.test", full_name: "Fixture",
    role, status: "ACTIVE", permissions: role === "COMMUNICATION_TEAM" ? ["campaigns.view"] : ["campaigns.view", "campaigns.manage"],
  } }));
  return render(<Provider store={store}>{children}</Provider>);
}

beforeEach(() => {
  vi.resetAllMocks();
  sessionStorage.clear();
  mockApi.getReadiness.mockResolvedValue(readiness);
  mockApi.estimateReach.mockImplementation(async (_id, channels) => ({
    eligible_segment_count: 5, unique_reachable_count: channels.includes("EMAIL") ? 5 : 3, estimated_at: date,
    channels: Object.fromEntries(channels.map(channel => [channel, channel === "EMAIL" ? {
      reachable_count: 5, preferred_count: 4, fallback_count: 1, by_selected_language: { en: 4, hi: 1 }, excluded_by_reason: {}, sms_segments: 0,
    } : { reachable_count: 3, preferred_count: 2, fallback_count: 1, by_selected_language: { en: 2, hi: 1 },
      excluded_by_reason: { MISSING_CONTACT: 1, CHANNEL_CONSENT_MISSING: 1 }, sms_segments: 3 } ])),
  }));
  mockApi.listRuns.mockResolvedValue({ count: 1, results: [run], next: null, previous: null });
  mockApi.getRun.mockResolvedValue(run);
  mockApi.listDeliveries.mockResolvedValue({ count: 24, results: [baseRow,
    { ...baseRow, id: 72, status: "UNKNOWN", reason_code: "PROVIDER_OUTCOME_UNKNOWN" },
    { ...baseRow, id: 73, status: "FAILED", reason_code: "PROVIDER_REJECTED_SMTP_451", retry_available: true },
  ], previous: null, next: "/page/2" });
});

afterEach(() => { cleanup(); store.dispatch(clearAuth()); });

describe("Campaign distribution screens", () => {
  it("waits for session restoration before requesting campaign data on a direct link", async () => {
    const restoredStore = configureStore({ reducer: { auth } });
    vi.mocked(useParams).mockReturnValue({ id: "7" });
    vi.mocked(useSearchParams).mockReturnValue(new URLSearchParams("tab=distribution") as ReturnType<typeof useSearchParams>);
    vi.mocked(getCampaignApi).mockResolvedValue({ ...campaign, title: "Library campaign" });
    vi.mocked(listCampaignHistoryApi).mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    render(<Provider store={restoredStore}><CampaignDetailPage /></Provider>);
    expect(getCampaignApi).not.toHaveBeenCalled();
    act(() => { restoredStore.dispatch(setAccessToken("restored-token")); });
    expect(getCampaignApi).not.toHaveBeenCalled();
    act(() => { restoredStore.dispatch(setAuthTokens({ accessToken: "restored-token", user: {
      id: 8, email: "reader@example.test", full_name: "Reader", role: "COMMUNICATION_TEAM", status: "ACTIVE", permissions: ["campaigns.view"],
    } })); });
    expect(await screen.findByText("Library campaign")).toBeInTheDocument();
    expect(getCampaignApi).toHaveBeenCalledWith(7);
  });

  it("allows editing approved language preview copy and syncs with backend", async () => {
    const onRefresh = vi.fn();
    mockApi.updateApprovedCopy.mockResolvedValue({ ...campaign });
    mount(<CampaignDistributionTab campaign={campaign} onScheduled={vi.fn()} onRefresh={onRefresh} />, "COMMUNICATION_TEAM");
    expect(await screen.findByText("Frozen library notice.")).toBeInTheDocument();
    const editButtons = screen.getAllByRole("button", { name: "Edit copy" });
    fireEvent.click(editButtons[0]);
    fireEvent.change(screen.getByLabelText("Subject"), { target: { value: "Updated library hours" } });
    fireEvent.change(screen.getByLabelText("Body"), { target: { value: "Updated notice body." } });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(mockApi.updateApprovedCopy).toHaveBeenCalledWith(7, {
      template_id: 5,
      language: "en",
      subject: "Updated library hours",
      body: "Updated notice body.",
    }));
    expect(await screen.findByText("Updated notice body.")).toBeInTheDocument();
    expect(onRefresh).toHaveBeenCalled();
  });

  it("uses rendered estimates, approved copy, and channel-specific exclusions for communication team (Email/SMS only)", async () => {
    mount(<CampaignDistributionTab campaign={campaign} onScheduled={vi.fn()} />, "COMMUNICATION_TEAM");
    expect(await screen.findByText("Distinct recipients")).toBeInTheDocument();
    expect(await screen.findByText("3 estimated rendered SMS segments")).toBeInTheDocument();
    expect(screen.getByText("Frozen library notice.")).toBeInTheDocument();
    expect(screen.getByText("पुस्तकालय का समय")).toBeInTheDocument();
    expect(screen.getByText("Missing channel contact")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review send now" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "WhatsApp" })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: "Push" })).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: "Email" }));
    await waitFor(() => expect(mockApi.estimateReach).toHaveBeenLastCalledWith(7, ["SMS"], expect.any(AbortSignal), false));
  });

  it("confirms a future recurring schedule with UTC data and reuses the key after a failed submission", async () => {
    const onScheduled = vi.fn();
    mockApi.submitSchedule.mockRejectedValueOnce(new Error("Connection interrupted"))
      .mockResolvedValueOnce({ id: 16, cadence: "WEEKLY", occurrences: [run] });
    mount(<CampaignDistributionTab campaign={campaign} onScheduled={onScheduled} />);
    await screen.findByText("Mailpit · local");
    await screen.findByText("Distinct recipients");
    fireEvent.click(screen.getByRole("radio", { name: "Schedule for later" }));
    const local = new Date(Date.now() + 3_600_000).toISOString().slice(0, 16);
    fireEvent.change(screen.getByLabelText("Scheduled date and time"), { target: { value: local } });
    fireEvent.change(screen.getByLabelText("Timezone"), { target: { value: "UTC" } });
    fireEvent.change(screen.getByLabelText("Repeat"), { target: { value: "WEEKLY" } });
    fireEvent.change(screen.getByLabelText("Occurrences (2–12)"), { target: { value: "13" } });
    fireEvent.click(screen.getByRole("button", { name: "Review schedule" }));
    expect(screen.getByText("Daily and weekly schedules require 2 to 12 occurrences.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Occurrences (2–12)"), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Review schedule" }));
    expect(mockApi.submitSchedule).not.toHaveBeenCalled();
    const dialog = screen.getByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Schedule delivery" }));
    await within(dialog).findByText("Action could not be completed");
    fireEvent.click(within(dialog).getByRole("button", { name: "Schedule delivery" }));
    await waitFor(() => expect(onScheduled).toHaveBeenCalledWith(31));
    const payload = { channels: ["EMAIL", "SMS"], scheduled_at: `${local}:00.000Z`, cadence: "WEEKLY", occurrence_count: 3 };
    const key = mockApi.submitSchedule.mock.calls[0][2];
    expect(mockApi.submitSchedule.mock.calls).toEqual([[7, payload, key], [7, payload, key]]);
  });

  it("lists incompatible audience languages and submits the opt-in English policy", async () => {
    const baseline = mockApi.estimateReach.getMockImplementation()!;
    mockApi.estimateReach.mockImplementation(async (...args) => ({
      ...await baseline(...args), missing_languages: { ta: 1 }, missing_english_channels: [],
    }));
    mockApi.submitSchedule.mockResolvedValue({ id: 16, cadence: "ONCE", occurrences: [run] });
    mount(<CampaignDistributionTab campaign={campaign} onScheduled={vi.fn()} />);
    expect(await screen.findByText("Tamil · 1 recipient")).toBeInTheDocument();
    const option = screen.getByRole("checkbox", { name: "Send in English anyway" });
    expect(option).not.toBeChecked();
    fireEvent.click(option);
    await waitFor(() => expect(mockApi.estimateReach).toHaveBeenLastCalledWith(7, ["EMAIL", "SMS"], expect.any(AbortSignal), true));
    await waitFor(() => expect(screen.getByRole("button", { name: "Review send now" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Review send now" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText(/will receive the approved English version/)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Queue delivery" }));
    await waitFor(() => expect(mockApi.submitSchedule).toHaveBeenCalledWith(7, {
      channels: ["EMAIL", "SMS"], fallback_to_english: true,
    }, expect.any(String)));
  });

  it("shows run-wide totals, masked rows, language fallback and server-gated retry", async () => {
    mockApi.retryDelivery.mockResolvedValue({ ...baseRow, id: 73, status: "RETRYING" });
    mount(<CampaignDeliveryTab campaignId={7} selectedRun={31} onSelectRun={vi.fn()} languages={["en", "hi"]} />);
    const table = await screen.findByRole("table", { name: "Campaign deliveries" });
    expect(within(table).getAllByText("English fallback for Tamil")).toHaveLength(3);
    expect(within(table).getAllByText("Contact hidden")).toHaveLength(3);
    const totals = screen.getByLabelText("Delivery totals");
    expect(within(totals).getByText("8")).toBeInTheDocument();
    expect(within(within(table).getByText("Unknown outcome").closest("tr")!).queryByRole("button", { name: "Retry delivery" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Filter status"), { target: { value: "FAILED" } });
    await waitFor(() => expect(mockApi.listDeliveries).toHaveBeenLastCalledWith(7, 31, 1, { status: "FAILED" }, expect.any(AbortSignal)));
    fireEvent.click(await screen.findByRole("button", { name: "Next page" }));
    await waitFor(() => expect(mockApi.listDeliveries).toHaveBeenLastCalledWith(7, 31, 2, { status: "FAILED" }, expect.any(AbortSignal)));
    fireEvent.click(await screen.findByRole("button", { name: "Retry delivery" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Queue retry" }));
    expect(await screen.findByText("Retry queued.")).toBeInTheDocument();
    expect(mockApi.retryDelivery).toHaveBeenCalledWith(7, 31, 73);
  });

  it("confirms cancellation and refreshes the run", async () => {
    mockApi.cancelSchedule.mockResolvedValue({ id: 16, cadence: "ONCE", occurrences: [run] });
    mount(<CampaignDeliveryTab campaignId={7} selectedRun={31} onSelectRun={vi.fn()} languages={[]} />);
    fireEvent.click(await screen.findByRole("button", { name: "Cancel schedule" }));
    const dialog = screen.getByRole("dialog");
    expect(mockApi.cancelSchedule).not.toHaveBeenCalled();
    mockApi.getRun.mockResolvedValue({ ...run, status: "CANCELLED", schedule_cancellable: false });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel schedule" }));
    expect(await screen.findByText("Schedule cancelled.")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("button", { name: "Cancel schedule" })).not.toBeInTheDocument());
    expect(mockApi.cancelSchedule).toHaveBeenCalledWith(7, 16);
  });

  it("shows zero sends and unavailable payloads for historical skipped attempts", async () => {
    mockApi.getRun.mockResolvedValue({ ...run, status: "COMPLETED", delivery_totals: { SKIPPED: 1 } });
    mockApi.listDeliveries.mockResolvedValue({ count: 1, next: null, previous: null, results: [{
      ...baseRow, status: "SKIPPED", selected_language: "", selection: "", reason_code: "MISSING_REQUIRED_PLACEHOLDER",
      missing_placeholders: ["contact_info"],
    }] });
    mockApi.getDeliveryContent.mockResolvedValue({
      channel: "SMS", outcome: "SKIPPED", attempt_number: 1, provider: "mock", payload: null,
    });
    mount(<CampaignDeliveryTab campaignId={7} selectedRun={31} onSelectRun={vi.fn()} languages={[]} />);
    expect(await screen.findByText("Completed · 0 messages sent")).toBeInTheDocument();
    expect(screen.getByText(/contact_info/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "View message" }));
    expect(await screen.findByText("Message content is unavailable for this attempt.")).toBeInTheDocument();
    expect(mockApi.getDeliveryContent).toHaveBeenCalledWith(7, 31, 71, expect.any(AbortSignal));
  });

  it("separates unavailable SMS opens from measured zero and selects a scoped run", async () => {
    mockApi.getEngagement.mockResolvedValue({
      campaign_id: 7, run_id: 31, as_of: date, unique_engaged_recipients: 1,
      metrics: { visit: 1, feedback: 1, participate: 0, unsubscribe: 0, provider_open: 1, proxy_open: 1, provider_click: 0 },
      delivery: [{ channel: "SMS", selected_language: "hi", status: "SIMULATED", count: 1 }],
      by_language: [{ channel: "EMAIL", language: "en", kind: "provider_open", count: 1 }],
      coverage: [
        { channel: "SMS", language: "hi", providers: ["mock"], tracked_actions: true },
        { channel: "EMAIL", language: "en", providers: ["brevo_fixture"], tracked_actions: false },
      ],
      ratings: { "5": 1 }, sentiment: { classified: 1 }, sentiment_labels: { positive: 1 },
      availability: { tracked_actions: true, provider_open_events: true },
    });
    const select = vi.fn();
    mount(<CampaignEngagementTab campaignId={7} runId={31} onSelectRun={select} />, "COMMUNICATION_TEAM");
    const sms = await screen.findByRole("region", { name: "SMS · Hindi" });
    expect(within(sms).getAllByText("Unavailable")).toHaveLength(2);
    expect(within(sms).getAllByText("0")).toHaveLength(4);
    expect(within(sms).getByText("SMS · sandbox")).toBeInTheDocument();
    expect(screen.getByText("Brevo · fixture")).toBeInTheDocument();
    expect(screen.getByLabelText("Ratings")).toHaveTextContent("5 out of 51");
    expect(mockApi.getEngagement).toHaveBeenCalledWith(7, 31, expect.any(AbortSignal));
    fireEvent.change(screen.getByLabelText("Engagement run"), { target: { value: "" } });
    expect(select).toHaveBeenCalledWith(null);
  });

  it("lets only administrators probe a provider, starting with a dry run and explicit confirmation", async () => {
    const manager = mount(<CampaignIntegrationsTab campaignId={7} />);
    await screen.findByText("Mailpit · local");
    expect(screen.queryByText("Administrator test send")).not.toBeInTheDocument();
    manager.unmount();
    mockApi.testProvider.mockResolvedValueOnce({ provider: "mock", result: "dry_run" })
      .mockResolvedValueOnce({ provider: "mock", result: "simulated" });
    mount(<CampaignIntegrationsTab campaignId={7} />, "ADMIN");
    await screen.findByText("SMS · local");
    fireEvent.change(screen.getByLabelText("Test channel"), { target: { value: "SMS" } });
    fireEvent.change(screen.getByLabelText("Test destination"), { target: { value: "+12025550101" } });
    expect(screen.getByRole("button", { name: "Review test send" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Dry run" }));
    await screen.findByText("Dry run passed");
    fireEvent.click(screen.getByRole("button", { name: "Review test send" }));
    expect(mockApi.testProvider).toHaveBeenCalledTimes(1);
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Submit test" }));
    expect(await screen.findByText("Test SMS simulated")).toBeInTheDocument();
    expect(mockApi.testProvider.mock.calls).toEqual([[7, "SMS", "+12025550101", false], [7, "SMS", "+12025550101", true]]);
  });
});
