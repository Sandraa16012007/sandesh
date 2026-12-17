import React from "react";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, cleanup, within } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";
import authReducer from "@/features/auth/authSlice";
import { setAuthTokens } from "@/features/auth/authSlice";
import healthReducer from "@/lib/store/slices/healthSlice";
import uiReducer from "@/lib/store/slices/uiSlice";
import type { DashboardSummaryResponse } from "@/types/dashboard";
import DashboardPage from "./page";

vi.mock("@/api/dashboard", () => ({
  fetchDashboardSummaryApi: vi.fn(),
  fetchDashboardEngagementApi: vi.fn(),
}));

const { fetchDashboardSummaryApi, fetchDashboardEngagementApi } = await import("@/api/dashboard");

const baseUser = {
  id: 1,
  email: "user@sandesh.gov.in",
  full_name: "Test User",
  role: "ADMIN",
  status: "ACTIVE",
} as const;

const baseSummary: DashboardSummaryResponse = {
  audience: { total: 1245, active: 1200, eligible: 900 },
  campaigns: {
    total: 10,
    by_status: { DRAFT: 3, PENDING_APPROVAL: 2, APPROVED: 5, CANCELLED: 0 },
  },
  templates: { total: 7, active: 5 },
  languages_covered: 4,
  audience_by_language: [{ language: "Tamil", nativeName: "தமிழ்", count: 1245, percentage: 100 }],
  audience_by_state: [{ state: "Tamil Nadu", count: 1245, displayCount: "1245", percentage: 100 }],
  audience_growth: [{ month: "2026-01", count: 112, displayValue: "112" }],
  recent_campaigns: [],
  pending_user_approval_count: 8,
  awaiting_approval: [
    { id: "appr-1", name: "Sunita Deshmukh", department: "Public Health", appliedTime: "Today, 09:35 AM", initials: "SD" },
  ],
};

function renderDashboard(
  rolePermissions: string[],
  summary: DashboardSummaryResponse = baseSummary
) {
  const store = configureStore({
    reducer: { auth: authReducer, health: healthReducer, ui: uiReducer },
  });
  store.dispatch(
    setAuthTokens({
      accessToken: "access_token",
      user: { ...baseUser, permissions: rolePermissions },
    })
  );
  vi.mocked(fetchDashboardSummaryApi).mockResolvedValue(summary);
  vi.mocked(fetchDashboardEngagementApi).mockResolvedValue({
    confirmed_reach: 46,
    engagement: { visit: 23, feedback: 17, participate: 11 },
  });
  render(
    <Provider store={store}>
      <DashboardPage />
    </Provider>
  );
}

/** The Pending Approvals card, scoped so numeric badges are unambiguous. */
function getPendingApprovalsCard(): HTMLElement {
  const card = screen
    .getByRole("link", { name: "Review all" })
    .closest("div.rounded-2xl");
  if (!card) throw new Error("Pending Approvals card not found");
  return card as HTMLElement;
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("DashboardPage role-based visibility", () => {
  it("shows API values for KPIs, charts, and campaign engagement", async () => {
    renderDashboard(["dashboard.view", "audience.view", "campaigns.view"]);
    const kpis = within(await screen.findByRole("region", { name: "Dashboard KPIs" }));
    expect(kpis.getByText("1,245")).toBeInTheDocument();
    expect(kpis.getByText("5")).toBeInTheDocument();
    expect(kpis.getByText("7")).toBeInTheDocument();
    expect(screen.getByText("Tamil")).toBeInTheDocument();
    expect(screen.getByText("Tamil Nadu")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Audience Growth" })).getByText("112")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Campaign Overview" })).getByText("10 total campaigns")).toBeInTheDocument();
    const engagement = within(screen.getByRole("region", { name: "Campaign Engagement" }));
    expect(await engagement.findByText("46")).toBeInTheDocument();
    expect(engagement.getByText("17")).toBeInTheDocument();
  });

  it("administrators see Pending Approvals with the live count", async () => {
    renderDashboard(["users.manage", "dashboard.view"]);
    await screen.findAllByText("Pending Approvals");
    const card = getPendingApprovalsCard();
    expect(within(card).getByText("8")).toBeInTheDocument();
    expect(screen.getByText("Sunita Deshmukh")).toBeInTheDocument();
  });

  it("non-administrators do not see the Pending Approvals card or its data", async () => {
    renderDashboard(["dashboard.view", "audience.view", "campaigns.view"]);
    await screen.findByText("Total Audience");
    expect(screen.queryByText("Sunita Deshmukh")).not.toBeInTheDocument();
    expect(
      screen.queryByText(/Registrations awaiting administrator approval/)
    ).not.toBeInTheDocument();
  });

  it("shows zero pending approvals for an administrator when none exist", async () => {
    renderDashboard(["users.manage", "dashboard.view"], {
      ...baseSummary,
      awaiting_approval: [],
      pending_user_approval_count: 0,
    });
    await screen.findAllByText("Pending Approvals");
    const card = getPendingApprovalsCard();
    expect(within(card).getByText("0")).toBeInTheDocument();
    expect(
      within(card).getByText(/No registrations are awaiting administrator approval/)
    ).toBeInTheDocument();
  });
});
