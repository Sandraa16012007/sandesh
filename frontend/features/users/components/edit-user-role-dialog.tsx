"use client";

import React, { useState } from "react";
import { updateUserApi } from "@/api/users";
import type { UserListItem, UserRole } from "@/types/users";
import { USER_ROLE_OPTIONS, getRoleLabel } from "../constants";
import { getInitials } from "../utils";
import { ConfirmActionDialog } from "./confirm-action-dialog";
import { FormField, SelectField } from "./form-controls";

export interface EditUserRoleDialogProps {
  user: UserListItem;
  onClose: () => void;
  onRoleChanged: (user: UserListItem) => void;
}

export function EditUserRoleDialog({
  user,
  onClose,
  onRoleChanged,
}: EditUserRoleDialogProps) {
  const [role, setRole] = useState<UserRole | "">("");

  const handleConfirm = async () => {
    if (!role || role === user.role) return;
    const updated = await updateUserApi(user.id, { role });
    onRoleChanged({ ...user, ...updated });
  };

  return (
    <ConfirmActionDialog
      title="Change this user's role?"
      description={
        user.role
          ? `${user.full_name} currently has the ${getRoleLabel(user.role)} role.`
          : `${user.full_name} has no role assigned yet.`
      }
      confirmLabel="Change role"
      variant="primary"
      onClose={onClose}
      validate={() => (role ? null : "Select a role.")}
      onConfirm={handleConfirm}
      onSuccess={onClose}
      errorTitle="Role could not be changed"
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

      <FormField
        label="New role"
        htmlFor="edit-user-role"
        required
        hint="The user&apos;s navigation and available actions update right away."
      >
        <SelectField
          id="edit-user-role"
          value={role}
          placeholder="Select a role"
          options={USER_ROLE_OPTIONS}
          onChange={(event) => {
            setRole(event.target.value as UserRole | "");
          }}
        />
      </FormField>
    </ConfirmActionDialog>
  );
}
