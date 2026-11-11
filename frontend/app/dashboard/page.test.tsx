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
}));

const { fetchDashboardSummaryApi } = (await import("@/api/dashboard")) as {
  fetchDashboardSummaryApi: ReturnType<typeof vi.fn>;
};

const baseUser = {
  id: 1,
  email: "user@sandesh.gov.in",
  full_name: "Test User",
  role: "ADMIN",
  status: "ACTIVE",
} as const;

const baseSummary = {
  audience: { total: 1245, active: 1200, eligible: 900 },
  campaigns: {
    total: 10,
    by_status: { DRAFT: 3, PENDING_APPROVAL: 2, APPROVED: 5, CANCELLED: 0 },
  },
  templates: { total: 7, active: 5 },
  languages_covered: 4,
  audience_by_language: [],
  audience_by_state: [],
  audience_growth: [],
  recent_campaigns: [],
  awaiting_approval: [
    { id: "appr-1", name: "Sunita Deshmukh", department: "Public Health", appliedTime: "Today, 09:35 AM", initials: "SD" },
  ],
};

function renderDashboard(
  rolePermissions: string[],
  summary: DashboardSummaryResponse = baseSummary as unknown as DashboardSummaryResponse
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
  (fetchDashboardSummaryApi as ReturnType<typeof vi.fn>).mockResolvedValue(
    summary
  );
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
  it("shows live KPI metrics to every role", async () => {
    renderDashboard(["dashboard.view", "audience.view"]);
    await screen.findByText("1,245");
    expect(screen.getByText("5")).toBeInTheDocument(); // approved campaigns
    expect(screen.getByText("7")).toBeInTheDocument(); // templates
  });

  it("administrators see Pending Approvals with the live count", async () => {
    renderDashboard(["users.manage", "dashboard.view"]);
    await screen.findAllByText("Pending Approvals");
    const card = getPendingApprovalsCard();
    expect(within(card).getByText("1")).toBeInTheDocument();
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
    });
    await screen.findAllByText("Pending Approvals");
    const card = getPendingApprovalsCard();
    expect(within(card).getByText("0")).toBeInTheDocument();
    expect(
      within(card).getByText(/No registrations are awaiting administrator approval/)
    ).toBeInTheDocument();
  });
});
