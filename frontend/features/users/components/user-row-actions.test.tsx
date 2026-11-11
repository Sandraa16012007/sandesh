import React from "react";
import { describe, expect, it, vi, afterEach } from "vitest";
import { render, fireEvent, screen, cleanup } from "@testing-library/react";
import { UserRowActions } from "./user-row-actions";
import type { UserListItem } from "@/types/users";

const baseUser: UserListItem = {
  id: 1,
  email: "asha@sandesh.gov.in",
  full_name: "Asha Worker",
  phone: "+919876543210",
  designation: "Health Worker",
  role: "COMMUNICATION_TEAM",
  department: null,
  status: "ACTIVE",
  created_at: "2026-01-01T00:00:00Z",
};

function renderActions(user: UserListItem, currentUserId?: number) {
  const callbacks = {
    onViewDetails: vi.fn(),
    onApprove: vi.fn(),
    onReject: vi.fn(),
    onChangeRole: vi.fn(),
    onDeactivate: vi.fn(),
    onReactivate: vi.fn(),
    onResendInvite: vi.fn(),
    onResetPassword: vi.fn(),
  };
  const testContainer = document.createElement("div");
  document.body.appendChild(testContainer);
  render(
    <UserRowActions user={user} currentUserId={currentUserId} {...callbacks} />,
    { container: testContainer }
  );
  return { ...callbacks, container: testContainer };
}

afterEach(() => {
  cleanup();
});

function openMenu() {
  fireEvent.click(screen.getByLabelText(/Actions for Asha Worker/));
}

function clickMenuItem(name: RegExp) {
  let item = screen.queryByRole("menuitem", { name });
  if (!item) {
    openMenu();
    item = screen.getByRole("menuitem", { name });
  }
  fireEvent.click(item);
}

describe("UserRowActions", () => {
  it("opens a menu that offers View details", () => {
    const { onViewDetails } = renderActions({ ...baseUser, status: "ACTIVE" });
    openMenu();

    const item = screen.getByRole("menuitem", { name: /View details/ });
    expect(item).toBeInTheDocument();
    fireEvent.click(item);

    expect(onViewDetails).toHaveBeenCalledWith(baseUser);
    // Menu closes after selecting an action.
    expect(screen.queryByRole("menuitem", { name: /View details/ })).not.toBeInTheDocument();
  });

  it("keeps the menu open when a pointer event starts inside it", () => {
    renderActions({ ...baseUser, status: "ACTIVE" });
    openMenu();

    const item = screen.getByRole("menuitem", { name: /Deactivate account…/ });
    fireEvent.pointerDown(item);
    fireEvent.mouseDown(item);

    expect(
      screen.getByRole("menuitem", { name: /Deactivate account…/ })
    ).toBeInTheDocument();
  });

  it("closes the menu when clicking outside", () => {
    renderActions({ ...baseUser, status: "ACTIVE" });
    openMenu();
    expect(screen.getByRole("menuitem", { name: /View details/ })).toBeInTheDocument();

    fireEvent.pointerDown(document.body);
    fireEvent.mouseDown(document.body);

    expect(
      screen.queryByRole("menuitem", { name: /View details/ })
    ).not.toBeInTheDocument();
  });

  it("shows Approve/Reject for PENDING users from any tab", () => {
    const { onApprove, onReject } = renderActions({
      ...baseUser,
      status: "PENDING",
      role: null,
    });
    openMenu();
    expect(screen.getByRole("menuitem", { name: /Approve…/ })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Reject…/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /Change role…/ })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /Deactivate account…/ })
    ).not.toBeInTheDocument();

    clickMenuItem(/Approve…/);
    expect(onApprove).toHaveBeenCalledTimes(1);
    clickMenuItem(/Reject…/);
    expect(onReject).toHaveBeenCalledTimes(1);
  });

  it("shows Change role, Deactivate and Reset password for ACTIVE users", () => {
    const { onChangeRole, onDeactivate } = renderActions({
      ...baseUser,
      status: "ACTIVE",
    });
    openMenu();
    expect(screen.getByRole("menuitem", { name: /Change role…/ })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Send password reset…/ })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Deactivate account…/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /Reactivate account…/ })
    ).not.toBeInTheDocument();

    clickMenuItem(/Change role…/);
    expect(onChangeRole).toHaveBeenCalledWith(baseUser);

    clickMenuItem(/Deactivate account…/);
    expect(onDeactivate).toHaveBeenCalledTimes(1);
  });

  it("hides self-deactivation and self role change for your own account", () => {
    renderActions({ ...baseUser, status: "ACTIVE" }, 1);
    openMenu();
    expect(
      screen.queryByRole("menuitem", { name: /Change role…/ })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /Deactivate account…/ })
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/You cannot deactivate your own account/)
    ).toBeInTheDocument();
  });

  it("shows Reactivate for DEACTIVATED users", () => {
    const { onReactivate } = renderActions({
      ...baseUser,
      status: "DEACTIVATED",
    });
    openMenu();
    expect(screen.getByRole("menuitem", { name: /Change role…/ })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Reactivate account…/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("menuitem", { name: /Deactivate account…/ })
    ).not.toBeInTheDocument();

    clickMenuItem(/Reactivate account…/);
    expect(onReactivate).toHaveBeenCalledTimes(1);
  });

  it("shows Resend invitation, Change role and Deactivate for INVITED users", () => {
    const { onResendInvite } = renderActions({
      ...baseUser,
      status: "INVITED",
    });
    openMenu();
    expect(screen.getByRole("menuitem", { name: /Resend invitation…/ })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Change role…/ })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Deactivate account…/ })).toBeInTheDocument();

    clickMenuItem(/Resend invitation…/);
    expect(onResendInvite).toHaveBeenCalledTimes(1);
  });
});
