"use client";

import React, { useState } from "react";
import { rejectUserApi } from "@/api/users";
import type { UserListItem } from "@/types/users";
import { getInitials } from "../utils";
import { ConfirmActionDialog } from "./confirm-action-dialog";
import { TextareaField } from "./form-controls";

export interface RejectUserDialogProps {
  user: UserListItem;
  onClose: () => void;
  onRejected: () => void;
}

export function RejectUserDialog({
  user,
  onClose,
  onRejected,
}: RejectUserDialogProps) {
  const [reason, setReason] = useState("");

  return (
    <ConfirmActionDialog
      title="Reject registration request?"
      description="The account will be deactivated and the user will not be able to sign in."
      confirmLabel="Reject request"
      variant="danger"
      cancelLabel="Keep pending"
      onClose={onClose}
      onConfirm={async () => {
        await rejectUserApi(user.id, reason);
      }}
      onSuccess={onRejected}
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
          htmlFor="reject-reason"
          className="block text-xs sm:text-sm font-semibold text-[#0F1222]"
        >
          Reason for rejection{" "}
          <span className="font-normal text-[#5B607A]">(optional)</span>
        </label>
        <TextareaField
          id="reject-reason"
          value={reason}
          maxLength={500}
          placeholder="Explain why access was declined. This is stored on the account."
          onChange={(event) => setReason(event.target.value)}
        />
        <p className="text-right text-[11px] text-[#5B607A]">
          {reason.length}/500
        </p>
      </div>
    </ConfirmActionDialog>
  );
}
