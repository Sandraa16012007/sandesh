import React from "react";
import { describe, expect, it, vi, afterEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { EditUserRoleDialog } from "./edit-user-role-dialog";
import { updateUserApi } from "@/api/users";
import type { UserListItem } from "@/types/users";

vi.mock("@/api/users", () => ({
  updateUserApi: vi.fn(),
}));

const user: UserListItem = {
  id: 7,
  email: "devika@sandesh.gov.in",
  full_name: "Devika Rao",
  phone: "+919876543210",
  designation: "Officer",
  role: "COMMUNICATION_TEAM",
  department: null,
  status: "ACTIVE",
  created_at: "2026-01-01T00:00:00Z",
};

afterEach(() => {
  vi.resetAllMocks();
});

describe("EditUserRoleDialog", () => {
  it("submits the role change and reports errors from the API", async () => {
    const onRoleChanged = vi.fn();
    const onClose = vi.fn();
    render(
      <EditUserRoleDialog user={user} onClose={onClose} onRoleChanged={onRoleChanged} />
    );

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Change this user's role?")).toBeInTheDocument();

    // No role selected: validation error, no API call.
    fireEvent.click(screen.getByRole("button", { name: /Change role/ }));
    expect(screen.getByText(/Select a role./)).toBeInTheDocument();
    expect(updateUserApi).not.toHaveBeenCalled();

    // Select a different role and confirm.
    const select = screen.getByLabelText(/New role/) as HTMLSelectElement;
    fireEvent.change(select, { target: { value: "ADMIN" } });
    fireEvent.click(screen.getByRole("button", { name: /Change role/ }));

    expect(updateUserApi).toHaveBeenCalledTimes(1);
    expect(updateUserApi).toHaveBeenCalledWith(7, { role: "ADMIN" });

    await vi.waitFor(() => {
      expect(onRoleChanged).toHaveBeenCalledTimes(1);
    });
    expect(onClose).toHaveBeenCalled();
  });

  it("surfaces backend validation errors inside the dialog", async () => {
    (updateUserApi as ReturnType<typeof vi.fn>).mockRejectedValueOnce({
      response: {
        status: 400,
        data: {
          error: {
            code: "validation_error",
            message: "Cannot demote the last active Administrator.",
            details: {},
          },
        },
      },
    });
    const onRoleChanged = vi.fn();
    render(
      <EditUserRoleDialog user={user} onClose={vi.fn()} onRoleChanged={onRoleChanged} />
    );

    const select = screen.getByLabelText(/New role/) as HTMLSelectElement;
    select.value = "ADMIN";
    fireEvent.change(select);
    fireEvent.click(screen.getByRole("button", { name: /Change role/ }));

    await vi.waitFor(() => {
      expect(screen.getByText(/Role could not be changed/)).toBeInTheDocument();
    });
    expect(screen.getByText(/last active Administrator/)).toBeInTheDocument();
    expect(onRoleChanged).not.toHaveBeenCalled();
  });
});
