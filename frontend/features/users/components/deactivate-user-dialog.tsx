"use client";

import React, { useState } from "react";
import { deactivateUserApi } from "@/api/users";
import type { UserActionTarget } from "../types";
import { getInitials } from "../utils";
import { ConfirmActionDialog } from "./confirm-action-dialog";
import { TextareaField } from "./form-controls";

export interface DeactivateUserDialogProps {
  user: UserActionTarget;
  onClose: () => void;
  onDeactivated: () => void;
}

export function DeactivateUserDialog({
  user,
  onClose,
  onDeactivated,
}: DeactivateUserDialogProps) {
  const [reason, setReason] = useState("");
  const trimmedReason = reason.trim();

  return (
    <ConfirmActionDialog
      title="Deactivate this account?"
      description="Deactivation immediately signs the user out and blocks access to the workspace until an administrator reactivates the account."
      confirmLabel="Deactivate account"
      variant="danger"
      onClose={onClose}
      validate={() =>
        trimmedReason.length === 0
          ? "Enter a reason for deactivation. It is recorded on the account."
          : null
      }
      onConfirm={async () => {
        await deactivateUserApi(user.id, trimmedReason);
      }}
      onSuccess={onDeactivated}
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

      <div className="space-y-1.5">
        <label
          htmlFor="deactivate-reason"
          className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
        >
          Reason for deactivation{" "}
          <span className="text-rose-600" aria-hidden="true">
            *
          </span>
        </label>
        <TextareaField
          id="deactivate-reason"
          value={reason}
          required
          maxLength={500}
          placeholder="e.g. Left the department on 12 Nov 2026"
          hasError={trimmedReason.length === 0 && reason.length > 0}
          onChange={(event) => setReason(event.target.value)}
        />
        <p className="text-right text-[11px] text-[#5B607A]">
          {reason.length}/500
        </p>
      </div>
    </ConfirmActionDialog>
  );
}
