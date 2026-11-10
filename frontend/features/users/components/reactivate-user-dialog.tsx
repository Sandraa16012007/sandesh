"use client";

import React, { useState } from "react";
import { activateUserApi } from "@/api/users";
import type { UserRole } from "@/types/users";
import { USER_ROLE_OPTIONS, getRoleLabel } from "../constants";
import type { UserActionTarget } from "../types";
import { getInitials } from "../utils";
import { ConfirmActionDialog } from "./confirm-action-dialog";
import { FormField, SelectField } from "./form-controls";

export interface ReactivateUserDialogProps {
  user: UserActionTarget;
  onClose: () => void;
  onReactivated: () => void;
}

export function ReactivateUserDialog({
  user,
  onClose,
  onReactivated,
}: ReactivateUserDialogProps) {
  const roleRequired = !user.role;
  const [role, setRole] = useState<UserRole | "">(user.role ?? "");

  return (
    <ConfirmActionDialog
      title="Reactivate this account?"
      description="The user will regain access to the workspace with the assigned role."
      confirmLabel="Reactivate account"
      variant="primary"
      onClose={onClose}
      validate={() =>
        roleRequired && !role
          ? "Select a role before reactivating this account."
          : null
      }
      onConfirm={async () => {
        await activateUserApi(user.id, role || undefined);
      }}
      onSuccess={onReactivated}
    >
      <div className="flex items-center gap-3 rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] p-3.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#F4F0FD] text-[11px] font-bold text-[#6D4FD3]">
          {getInitials(user.full_name)}
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-[#0F1222]">
            {user.full_name}
          </p>
          <p className="truncate text-xs text-[#5B607A]">{user.email}</p>
        </div>
      </div>

      {roleRequired ? (
        <FormField
          label="Assign role"
          htmlFor="reactivate-role"
          required
          hint="This account has no role on record. Assign one to reactivate it."
        >
          <SelectField
            id="reactivate-role"
            value={role}
            placeholder="Select a role"
            options={USER_ROLE_OPTIONS}
            onChange={(event) => setRole(event.target.value as UserRole | "")}
          />
        </FormField>
      ) : (
        <p className="rounded-xl border border-[#E9E2FB] bg-[#F5F3FF] px-3.5 py-2.5 text-xs text-[#5B607A]">
          Restores access with the{" "}
          <span className="font-semibold text-[#6D4FD3]">
            {getRoleLabel(user.role)}
          </span>{" "}
          role.
        </p>
      )}
    </ConfirmActionDialog>
  );
}
