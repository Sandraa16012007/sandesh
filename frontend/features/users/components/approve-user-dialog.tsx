"use client";

import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { approveUserApi } from "@/api/users";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { UserDetail, UserListItem, UserRole } from "@/types/users";
import { USER_ROLE_OPTIONS, getRoleLabel } from "../constants";
import { formatDate, getInitials } from "../utils";
import { Modal } from "./modal";
import { FormField, SelectField } from "./form-controls";
import { InlineAlert } from "./inline-alert";

export interface ApproveUserDialogProps {
  user: UserListItem;
  onClose: () => void;
  onApproved: (user: UserDetail) => void;
}

export function ApproveUserDialog({
  user,
  onClose,
  onApproved,
}: ApproveUserDialogProps) {
  const [role, setRole] = useState<UserRole | "">("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [serverError, setServerError] = useState<ParsedApiError | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);

    if (!role) {
      setValidationError("Select a role before approving this registration.");
      return;
    }
    setValidationError(null);

    try {
      setIsSubmitting(true);
      const approved = await approveUserApi(user.id, role);
      setIsSubmitting(false);
      onApproved(approved);
    } catch (error: unknown) {
      setServerError(parseApiError(error));
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      busy={isSubmitting}
      title="Approve registration"
      description="Assign a role to activate this account."
      size="md"
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        <div className="flex items-center gap-3 rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] p-3.5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#F4F0FD] text-xs font-bold text-[#6D4FD3]">
            {getInitials(user.full_name)}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-[#0F1222]">
              {user.full_name}
            </p>
            <p className="truncate text-xs text-[#5B607A]">{user.email}</p>
            <p className="mt-0.5 text-[11px] text-[#5B607A]">
              Registered {formatDate(user.created_at)}
            </p>
          </div>
        </div>

        {serverError && (
          <InlineAlert tone="error" title="Approval failed">
            {serverError.message}
          </InlineAlert>
        )}

        <FormField
          label="Assign role"
          htmlFor="approve-role"
          required
          error={validationError}
          hint={
            role
              ? `${getRoleLabel(role)} permissions take effect immediately after approval.`
              : "A role is required before this user can sign in."
          }
        >
          <SelectField
            id="approve-role"
            value={role}
            placeholder="Select a role"
            options={USER_ROLE_OPTIONS}
            hasError={Boolean(validationError)}
            disabled={isSubmitting}
            onChange={(event) => {
              setRole(event.target.value as UserRole | "");
              if (validationError) setValidationError(null);
            }}
          />
        </FormField>

        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2.5">
          <Button
            type="button"
            variant="outline"
            onClick={onClose}
            disabled={isSubmitting}
          >
            Cancel
          </Button>
          <Button type="submit" variant="primary" isLoading={isSubmitting}>
            Approve user
          </Button>
        </div>
      </form>
    </Modal>
  );
}
