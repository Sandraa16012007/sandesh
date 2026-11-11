import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";

import authReducer, { setAuthTokens } from "@/features/auth/authSlice";
import healthReducer from "@/lib/store/slices/healthSlice";
import uiReducer from "@/lib/store/slices/uiSlice";
import type { UserProfile } from "@/types/auth";
import type { AudienceMemberListItem, AudienceStats } from "@/types/audience";
import * as audienceApi from "@/api/audience";
import { AudienceView } from "./audience-view";

vi.mock("@/api/audience", () => ({
  listAudienceApi: vi.fn(),
  getAudienceMemberApi: vi.fn(),
  createAudienceMemberApi: vi.fn(),
  updateAudienceMemberApi: vi.fn(),
  deleteAudienceMemberApi: vi.fn(),
  activateAudienceMemberApi: vi.fn(),
  deactivateAudienceMemberApi: vi.fn(),
  optOutAudienceMemberApi: vi.fn(),
  getAudienceStatsApi: vi.fn(),
  listLanguagesApi: vi.fn(),
  listStatesApi: vi.fn(),
  listDistrictsApi: vi.fn(),
  listOccupationsApi: vi.fn(),
  listDepartmentsApi: vi.fn(),
}));

const listAudienceApi = vi.mocked(audienceApi.listAudienceApi);
const getAudienceStatsApi = vi.mocked(audienceApi.getAudienceStatsApi);
const listLanguagesApi = vi.mocked(audienceApi.listLanguagesApi);
const listStatesApi = vi.mocked(audienceApi.listStatesApi);
const listDistrictsApi = vi.mocked(audienceApi.listDistrictsApi);
const listOccupationsApi = vi.mocked(audienceApi.listOccupationsApi);
const listDepartmentsApi = vi.mocked(audienceApi.listDepartmentsApi);

const admin = {
  id: 1,
  email: "admin@sandesh.gov.in",
  full_name: "Admin User",
  role: "ADMIN",
  status: "ACTIVE",
  permissions: ["audience.view", "audience.write", "audience.import"],
};

const ZERO_STATS: AudienceStats = {
  total: 0,
  active: 0,
  inactive: 0,
  opted_out: 0,
  no_consent: 0,
  by_language: [],
  by_state: [],
};

const MEMBER: AudienceMemberListItem = {
  id: 12,
  full_name: "Asha Verma",
  email: "asha@example.org",
  phone: "+919876543210",
  age: 35,
  gender: "FEMALE",
  preferred_language: { code: "hi", name: "Hindi", native_name: "हिन्दी" },
  state: { id: 1, name: "Maharashtra" },
  district: { id: 3, name: "Pune", state_id: 1 },
  city: "Pune",
  occupation: { id: 2, name: "Government Employee" },
  department: { id: 4, name: "Health" },
  designation: "Officer",
  organization_name: "Ministry of Health",
  is_active: true,
  is_unsubscribed: false,
  consent_given: true,
  consent_email: true,
  consent_sms: false,
  consent_whatsapp: false,
  consent_push: false,
  source: "MANUAL",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

function renderView() {
  const store = configureStore({
    reducer: { auth: authReducer, health: healthReducer, ui: uiReducer },
  });
  store.dispatch(
    setAuthTokens({
      accessToken: "access_token",
      user: admin as unknown as UserProfile,
    })
  );

  return render(
    <Provider store={store}>
      <AudienceView />
    </Provider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  listAudienceApi.mockResolvedValue({
    count: 0,
    next: null,
    previous: null,
    results: [],
  });
  getAudienceStatsApi.mockResolvedValue(ZERO_STATS);
  listLanguagesApi.mockResolvedValue([]);
  listStatesApi.mockResolvedValue([]);
  listDistrictsApi.mockResolvedValue([]);
  listOccupationsApi.mockResolvedValue([]);
  listDepartmentsApi.mockResolvedValue([]);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("AudienceView", () => {
  it("renders the required heading, description and summary cards", async () => {
    renderView();

    expect(
      screen.getByRole("heading", { name: "Audience", level: 1 })
    ).toBeInTheDocument();
    expect(
      screen.getByText("Manage the people your campaigns are designed to reach.")
    ).toBeInTheDocument();

    expect(screen.getByText("Total Audience")).toBeInTheDocument();
    expect(screen.getAllByText("Active").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Inactive").length).toBeGreaterThan(0);
    expect(screen.getByText("Opted Out")).toBeInTheDocument();

    expect(
      screen.getByRole("link", { name: /Add Audience/ })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /Import CSV/ })
    ).toHaveAttribute("href", "/audience/import");
    expect(
      screen.getByRole("link", { name: /Import history/ })
    ).toHaveAttribute("href", "/audience/imports");
    expect(
      screen.getByPlaceholderText("Search by name, email or phone")
    ).toBeInTheDocument();

    await screen.findByText(/Add a recipient or import a CSV to get started/);
  });

  it("renders audience rows returned by the API", async () => {
    listAudienceApi.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [MEMBER],
    });
    getAudienceStatsApi.mockResolvedValue({
      ...ZERO_STATS,
      total: 1,
      active: 1,
    });

    renderView();

    expect(await screen.findByText("Asha Verma")).toBeInTheDocument();
    expect(screen.getByText("asha@example.org")).toBeInTheDocument();
    expect(screen.getByText("+919876543210")).toBeInTheDocument();
    expect(screen.getByText(/Maharashtra/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View" })).toHaveAttribute(
      "href",
      "/audience/12"
    );
  });

  it("sends the debounced search to the server-side API", async () => {
    renderView();
    await screen.findByText(/Add a recipient or import a CSV to get started/);

    fireEvent.change(screen.getByLabelText("Search audience"), {
      target: { value: "asha" },
    });

    await waitFor(
      () => {
        expect(listAudienceApi).toHaveBeenLastCalledWith(
          expect.objectContaining({ search: "asha", page: 1, page_size: 20 })
        );
      },
      { timeout: 2000 }
    );
  });
});
