"use client";

import React from "react";
import { resetUserPasswordApi } from "@/api/users";
import type { UserActionTarget } from "../types";
import { ConfirmActionDialog } from "./confirm-action-dialog";

export interface ResetPasswordDialogProps {
  user: UserActionTarget;
  onClose: () => void;
  onSent: () => void;
}

export function ResetPasswordDialog({
  user,
  onClose,
  onSent,
}: ResetPasswordDialogProps) {
  return (
    <ConfirmActionDialog
      title="Send password reset link?"
      description="The user will receive a one-time link to choose a new password."
      confirmLabel="Send reset link"
      onClose={onClose}
      onConfirm={async () => {
        await resetUserPasswordApi(user.id);
      }}
      onSuccess={onSent}
      errorTitle="Reset email could not be sent"
    >
      <p className="rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3.5 py-3 text-xs text-[#5B607A]">
        Reset email:{" "}
        <span className="font-semibold text-[#0F1222]">{user.email}</span>
      </p>
    </ConfirmActionDialog>
  );
}
