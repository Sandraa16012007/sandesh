import React from "react";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";
import authReducer from "@/features/auth/authSlice";
import { setAuthTokens } from "@/features/auth/authSlice";
import healthReducer from "@/lib/store/slices/healthSlice";
import uiReducer from "@/lib/store/slices/uiSlice";
import type { UserProfile } from "@/types/auth";
import type { UserListItem } from "@/types/users";
import { UserManagementView } from "./user-management-view";
import * as usersApi from "@/api/users";

const listUsersApi = vi.mocked(usersApi.listUsersApi);
const getUserApi = vi.mocked(usersApi.getUserApi);
const updateUserApi = vi.mocked(usersApi.updateUserApi);
const deactivateUserApi = vi.mocked(usersApi.deactivateUserApi);
const approveUserApi = vi.mocked(usersApi.approveUserApi);

vi.mock("@/api/users", () => ({
  listUsersApi: vi.fn(),
  getUserApi: vi.fn(),
  updateUserApi: vi.fn(),
  deactivateUserApi: vi.fn(),
  rejectUserApi: vi.fn(),
  approveUserApi: vi.fn(),
  activateUserApi: vi.fn(),
  resendInviteApi: vi.fn(),
  resetUserPasswordApi: vi.fn(),
}));

const adminUser = {
  id: 1,
  email: "admin@sandesh.gov.in",
  full_name: "Admin User",
  role: "ADMIN",
  status: "ACTIVE",
  permissions: ["users.manage", "dashboard.view"],
};

const pendingUser = {
  id: 2,
  email: "pending@sandesh.gov.in",
  full_name: "Pending Registrant",
  phone: null,
  designation: "Officer",
  role: null,
  department: null,
  status: "PENDING" as const,
  created_at: "2026-01-01T00:00:00Z",
  deactivation_reason: "",
  invited_by: null,
  approved_by: null,
  approved_at: null,
  updated_at: "2026-01-01T00:00:00Z",
  last_login: null,
  permissions: [],
};

function renderView(
  storeUsers: UserListItem[] = [pendingUser],
  initialStatus: "" | "PENDING" = ""
) {
  const store = configureStore({
    reducer: { auth: authReducer, health: healthReducer, ui: uiReducer },
  });
  store.dispatch(
    setAuthTokens({
      accessToken: "access_token",
      user: adminUser as unknown as UserProfile,
    })
  );
  listUsersApi.mockResolvedValue({
    count: storeUsers.length,
    next: null,
    previous: null,
    results: storeUsers,
  });
  updateUserApi.mockResolvedValue({ ...pendingUser, status: "ACTIVE", role: "ADMIN" });
  approveUserApi.mockResolvedValue({ ...pendingUser, status: "ACTIVE", role: "COMMUNICATION_TEAM" });
  deactivateUserApi.mockResolvedValue({ ...pendingUser, status: "DEACTIVATED" });
  getUserApi.mockResolvedValue(pendingUser);
  return render(
    <Provider store={store}>
      <UserManagementView initialStatus={initialStatus} />
    </Provider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("UserManagementView action menu across tabs", () => {
  it("approves a pending user from the All Users tab", async () => {
    renderView([pendingUser]);
    await screen.findByText("Pending Registrant");

    fireEvent.click(screen.getByLabelText(/Actions for Pending Registrant/));
    fireEvent.click(screen.getByRole("menuitem", { name: /Approve…/ }));

    fireEvent.change(screen.getByLabelText(/Assign role/), {
      target: { value: "COMMUNICATION_TEAM" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Approve user/ }));

    await vi.waitFor(() => {
      expect(approveUserApi).toHaveBeenCalledWith(2, "COMMUNICATION_TEAM");
    });
    await vi.waitFor(() => {
      expect(screen.getByText(/Registration approved/)).toBeInTheDocument();
    });
  }, 15000);

  it("opens the user details modal from the action menu", async () => {
    const activeUser = { ...pendingUser, id: 5, full_name: "Detail Staff", status: "ACTIVE" as const, role: "COMMUNICATION_TEAM" as const };
    renderView([activeUser]);
    await screen.findByText("Detail Staff");

    fireEvent.click(screen.getByLabelText(/Actions for Detail Staff/));
    fireEvent.click(screen.getByRole("menuitem", { name: /View details/ }));

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText(/User details/)).toBeInTheDocument();
    expect(getUserApi).toHaveBeenCalledWith(5);

    fireEvent.click(screen.getByRole("button", { name: /^Close$/ }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("changes a user's role from the All Users tab and refreshes the list", async () => {
    const activeUser = { ...pendingUser, id: 3, full_name: "Active Staff", status: "ACTIVE" as const, role: "COMMUNICATION_TEAM" as const };
    renderView([activeUser]);
    await screen.findByText("Active Staff");

    fireEvent.click(screen.getByLabelText(/Actions for Active Staff/));
    fireEvent.click(screen.getByRole("menuitem", { name: /Change role/ }));

    fireEvent.change(screen.getByLabelText(/New role/), { target: { value: "ADMIN" } });
    fireEvent.click(screen.getByRole("button", { name: /Change role/ }));

    await vi.waitFor(() => {
      expect(updateUserApi).toHaveBeenCalledWith(3, { role: "ADMIN" });
    });
    await vi.waitFor(() => {
      expect(screen.getByText(/Role updated/)).toBeInTheDocument();
    });
  });

  it("deactivates a user with a required reason and refreshes the list", async () => {
    const activeUser = { ...pendingUser, id: 4, full_name: "Leaving Staff", status: "ACTIVE" as const, role: "CAMPAIGN_MANAGER" as const };
    deactivateUserApi.mockResolvedValue({
      ...activeUser,
      status: "DEACTIVATED",
    });
    renderView([activeUser]);
    await screen.findByText("Leaving Staff");

    fireEvent.click(screen.getByLabelText(/Actions for Leaving Staff/));
    fireEvent.click(screen.getByRole("menuitem", { name: /Deactivate account/ }));

    // Missing reason: validation error, no API call.
    fireEvent.click(screen.getByRole("button", { name: /Deactivate account/ }));
    expect(deactivateUserApi).not.toHaveBeenCalled();
    expect(screen.getByText(/Enter a reason for deactivation/)).toBeInTheDocument();

    // With a reason: API call + refresh + banner.
    fireEvent.change(screen.getByLabelText(/Reason for deactivation/), {
      target: { value: "Left the department" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Deactivate account/ }));

    await vi.waitFor(() => {
      expect(deactivateUserApi).toHaveBeenCalledWith(4, "Left the department");
    });
    await vi.waitFor(() => {
      expect(screen.getByText(/Account deactivated/)).toBeInTheDocument();
    });
  });

  it("shows the same three-dot action menu on the Pending approvals tab", async () => {
    renderView([pendingUser], "PENDING");
    await screen.findByText("Pending Registrant");

    // Same menu as every other tab — no tab-specific button row.
    fireEvent.click(screen.getByLabelText(/Actions for Pending Registrant/));
    expect(screen.getByRole("menuitem", { name: /Approve…/ })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Reject…/ })).toBeInTheDocument();
  });

  it("does not offer deactivation or role change for your own account", async () => {
    const ownAccount = { ...pendingUser, id: 1, full_name: "Admin User", status: "ACTIVE" as const, role: "ADMIN" as const };
    renderView([ownAccount]);
    await screen.findByText("Admin User");

    fireEvent.click(screen.getByLabelText(/Actions for Admin User/));
    expect(screen.queryByRole("menuitem", { name: /Deactivate account/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("menuitem", { name: /Change role/ })).not.toBeInTheDocument();
    expect(screen.getByText(/You cannot deactivate your own account/)).toBeInTheDocument();
  });
});
