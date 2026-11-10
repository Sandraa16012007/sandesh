"use client";

import React from "react";
import { resendInviteApi } from "@/api/users";
import type { UserActionTarget } from "../types";
import { ConfirmActionDialog } from "./confirm-action-dialog";

export interface ResendInviteDialogProps {
  user: UserActionTarget;
  onClose: () => void;
  onResent: () => void;
}

export function ResendInviteDialog({
  user,
  onClose,
  onResent,
}: ResendInviteDialogProps) {
  return (
    <ConfirmActionDialog
      title="Resend invitation?"
      description="A fresh invitation email will be sent to this address."
      confirmLabel="Resend invitation"
      onClose={onClose}
      onConfirm={async () => {
        await resendInviteApi(user.id);
      }}
      onSuccess={onResent}
      errorTitle="Invitation could not be resent"
    >
      <p className="rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3.5 py-3 text-xs text-[#5B607A]">
        Invitation email:{" "}
        <span className="font-semibold text-[#0F1222]">{user.email}</span>
      </p>
    </ConfirmActionDialog>
  );
}
