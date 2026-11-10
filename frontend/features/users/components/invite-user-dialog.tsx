"use client";

import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { Button } from "@/components/ui/button";
import { CheckIcon } from "@/components/icons";
import { inviteUserApi } from "@/api/users";
import {
  getFieldError,
  parseApiError,
  type ParsedApiError,
} from "@/lib/api-error";
import type { UserRole } from "@/types/users";
import { USER_ROLE_OPTIONS } from "../constants";
import { inviteUserSchema, type InviteUserFormData } from "../schemas";
import { Modal } from "./modal";
import { FormField, SelectField, inputClasses } from "./form-controls";
import { InlineAlert } from "./inline-alert";

export interface InviteUserDialogProps {
  open: boolean;
  onClose: () => void;
  onInvited: () => void;
}

export function InviteUserDialog({
  open,
  onClose,
  onInvited,
}: InviteUserDialogProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Invite a team member"
      description="Give a team member access to the SANDESH workspace."
    >
      {open && <InviteUserForm onClose={onClose} onInvited={onInvited} />}
    </Modal>
  );
}

function InviteUserForm({
  onClose,
  onInvited,
}: {
  onClose: () => void;
  onInvited: () => void;
}) {
  const [serverError, setServerError] = useState<ParsedApiError | null>(null);
  const [isSent, setIsSent] = useState(false);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<InviteUserFormData>({
    resolver: zodResolver(inviteUserSchema),
    defaultValues: {
      full_name: "",
      email: "",
      role: "",
    },
  });

  const onSubmit = async (data: InviteUserFormData) => {
    setServerError(null);
    try {
      await inviteUserApi({
        full_name: data.full_name,
        email: data.email,
        role: data.role as UserRole,
      });
      setIsSent(true);
      onInvited();
    } catch (error: unknown) {
      const parsed = parseApiError(error);
      setServerError(parsed);

      const fieldErrors: Array<keyof InviteUserFormData> = [
        "full_name",
        "email",
        "role",
      ];
      fieldErrors.forEach((field) => {
        const message = getFieldError(parsed, field);
        if (message) setError(field, { type: "server", message });
      });
    }
  };

  if (isSent) {
    return (
      <div className="space-y-5">
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900"
        >
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
              <CheckIcon size={16} strokeWidth={2.6} />
            </span>
            <div>
              <p className="text-sm font-bold">Invitation sent</p>
              <p className="mt-1 text-xs sm:text-sm">
                Invitation sent. The user can set their password using the link
                in their email.
              </p>
            </div>
          </div>
        </div>

        <div className="flex justify-end">
          <Button type="button" variant="primary" onClick={onClose}>
            Done
          </Button>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      {serverError && (
        <InlineAlert tone="error" title="Invitation could not be sent">
          {serverError.message}
        </InlineAlert>
      )}

      <FormField
        label="Full name"
        htmlFor="invite-full-name"
        required
        error={errors.full_name?.message}
      >
        <input
          id="invite-full-name"
          type="text"
          autoComplete="name"
          placeholder="e.g. Priya Nair"
          disabled={isSubmitting}
          className={inputClasses(Boolean(errors.full_name))}
          {...register("full_name")}
        />
      </FormField>

      <FormField
        label="Email address"
        htmlFor="invite-email"
        required
        error={errors.email?.message}
      >
        <input
          id="invite-email"
          type="email"
          autoComplete="email"
          placeholder="e.g. name@organization.gov.in"
          disabled={isSubmitting}
          className={inputClasses(Boolean(errors.email))}
          {...register("email")}
        />
      </FormField>

      <FormField
        label="Role"
        htmlFor="invite-role"
        required
        hint="Administrators can manage users and workspace settings."
        error={errors.role?.message}
      >
        <SelectField
          id="invite-role"
          placeholder="Select a role"
          options={USER_ROLE_OPTIONS}
          hasError={Boolean(errors.role)}
          disabled={isSubmitting}
          {...register("role")}
        />
      </FormField>

      <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2.5 pt-2">
        <Button
          type="button"
          variant="outline"
          onClick={onClose}
          disabled={isSubmitting}
        >
          Cancel
        </Button>
        <Button type="submit" variant="primary" isLoading={isSubmitting}>
          Send invitation
        </Button>
      </div>
    </form>
  );
}
