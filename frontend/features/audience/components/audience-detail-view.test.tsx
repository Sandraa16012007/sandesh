import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";

import authReducer, { setAuthTokens } from "@/features/auth/authSlice";
import healthReducer from "@/lib/store/slices/healthSlice";
import uiReducer from "@/lib/store/slices/uiSlice";
import type { UserProfile } from "@/types/auth";
import type { AudienceMember } from "@/types/audience";
import * as audienceApi from "@/api/audience";
import { AudienceDetailView } from "./audience-detail-view";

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

const getAudienceMemberApi = vi.mocked(audienceApi.getAudienceMemberApi);
const deactivateAudienceMemberApi = vi.mocked(
  audienceApi.deactivateAudienceMemberApi
);

const MEMBER: AudienceMember = {
  id: 12,
  full_name: "Asha Verma",
  email: "asha@example.org",
  phone: "+919876543210",
  age: 35,
  gender: "FEMALE",
  date_of_birth: "1990-04-12",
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
  consent_source: "Registration form 2026",
  consent_recorded_at: "2026-01-02T00:00:00Z",
  consent_email: true,
  consent_sms: false,
  consent_whatsapp: false,
  consent_push: false,
  source: "MANUAL",
  deactivated_at: null,
  unsubscribed_at: null,
  engagement_score: null,
  last_engaged_at: null,
  created_by: 1,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

function renderDetail(role: "ADMIN" | "COMMUNICATION_TEAM") {
  const user =
    role === "ADMIN"
      ? {
          id: 1,
          email: "admin@sandesh.gov.in",
          full_name: "Admin User",
          role,
          status: "ACTIVE",
          permissions: ["audience.view", "audience.write"],
        }
      : {
          id: 2,
          email: "comm@sandesh.gov.in",
          full_name: "Comm User",
          role,
          status: "ACTIVE",
          permissions: ["audience.view"],
        };

  const store = configureStore({
    reducer: { auth: authReducer, health: healthReducer, ui: uiReducer },
  });
  store.dispatch(
    setAuthTokens({
      accessToken: "access_token",
      user: user as unknown as UserProfile,
    })
  );

  return render(
    <Provider store={store}>
      <AudienceDetailView audienceId="12" />
    </Provider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  getAudienceMemberApi.mockResolvedValue({ ...MEMBER });
  deactivateAudienceMemberApi.mockResolvedValue({
    ...MEMBER,
    is_active: false,
    deactivated_at: "2026-02-01T00:00:00Z",
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("AudienceDetailView", () => {
  it("renders full details, derived age, consent and admin actions", async () => {
    renderDetail("ADMIN");

    expect(await screen.findByRole("heading", { name: "Asha Verma" })).toBeInTheDocument();
    expect(screen.getByText("asha@example.org")).toBeInTheDocument();
    expect(screen.getAllByText(/Maharashtra/).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Pune").length).toBeGreaterThan(0);
    expect(screen.getByText("Hindi (हिन्दी)")).toBeInTheDocument();
    expect(screen.getByText("Registration form 2026")).toBeInTheDocument();
    expect(screen.getByText("Email")).toBeInTheDocument();

    expect(screen.getByRole("link", { name: "Edit" })).toHaveAttribute(
      "href",
      "/audience/12/edit"
    );
    expect(screen.getByRole("button", { name: "Deactivate" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Mark opted out" })
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete" })).toBeInTheDocument();
  });

  it("hides write actions for the Communication Team", async () => {
    renderDetail("COMMUNICATION_TEAM");

    expect(await screen.findByRole("heading", { name: "Asha Verma" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Deactivate" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Mark opted out" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Delete" })
    ).not.toBeInTheDocument();
  });

  it("deactivates the member after confirmation", async () => {
    renderDetail("ADMIN");
    await screen.findByRole("heading", { name: "Asha Verma" });

    fireEvent.click(screen.getByRole("button", { name: "Deactivate" }));
    const dialog = screen.getByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Deactivate" }));

    await waitFor(() => {
      expect(deactivateAudienceMemberApi).toHaveBeenCalledWith(12);
    });
    expect(
      await screen.findByText(/Audience member deactivated/)
    ).toBeInTheDocument();
    expect(getAudienceMemberApi).toHaveBeenCalledTimes(2);
  });

  it("marks the member opted out only after confirmation", async () => {
    const optOut = vi.mocked(audienceApi.optOutAudienceMemberApi);
    optOut.mockResolvedValue({
      ...MEMBER,
      is_unsubscribed: true,
      unsubscribed_at: "2026-02-01T00:00:00Z",
    });
    renderDetail("ADMIN");
    await screen.findByRole("heading", { name: "Asha Verma" });

    fireEvent.click(screen.getByRole("button", { name: "Mark opted out" }));
    expect(optOut).not.toHaveBeenCalled();

    const dialog = screen.getByRole("dialog");
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Mark opted out" })
    );

    await waitFor(() => {
      expect(optOut).toHaveBeenCalledWith(12);
    });
    expect(await screen.findByText(/Recipient opted out/)).toBeInTheDocument();
  });
});
