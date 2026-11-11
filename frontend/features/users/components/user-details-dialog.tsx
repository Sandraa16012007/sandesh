"use client";

import React from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import type { UserListItem } from "@/types/users";
import { getRoleLabel, getStatusLabel } from "../constants";
import { useUserDetail } from "../hooks/useUserDetail";
import { formatDate, formatDateTime, getInitials } from "../utils";
import { InlineAlert } from "./inline-alert";
import { Modal } from "./modal";
import { RoleBadge, UserStatusBadge } from "./user-badges";

export interface UserDetailsDialogProps {
  user: UserListItem;
  onClose: () => void;
}

/**
 * Read-only details modal opened from the table's three-dot menu.
 * Loads the full record so admins can confirm who they are acting on without
 * leaving the list, then optionally jump to the full profile page.
 */
export function UserDetailsDialog({ user, onClose }: UserDetailsDialogProps) {
  const { user: detail, error } = useUserDetail(user.id);
  const record = detail ?? user;

  const rows: Array<{ label: string; value: React.ReactNode }> = [
    { label: "Email", value: record.email },
    { label: "Phone", value: record.phone || "—" },
    { label: "Designation", value: record.designation || "Not set" },
    { label: "Department", value: record.department?.name ?? "Not assigned" },
    { label: "Role", value: <RoleBadge role={record.role} /> },
    { label: "Status", value: <UserStatusBadge status={record.status} /> },
    { label: "Date created", value: formatDate(record.created_at) },
  ];

  if (detail) {
    rows.push(
      { label: "Last sign in", value: formatDateTime(detail.last_login) },
      {
        label: "Invited by",
        value: detail.invited_by ? (
          <span>
            {detail.invited_by.full_name}
            <span className="block text-[11px] text-[#5B607A]">
              {detail.invited_by.email}
            </span>
          </span>
        ) : (
          "—"
        ),
      },
      {
        label: "Approved by",
        value: detail.approved_by ? (
          <span>
            {detail.approved_by.full_name}
            <span className="block text-[11px] text-[#5B607A]">
              {formatDateTime(detail.approved_at)}
            </span>
          </span>
        ) : (
          "—"
        ),
      }
    );
  }

  return (
    <Modal
      open
      onClose={onClose}
      title="User details"
      description={`${getRoleLabel(record.role)} · ${getStatusLabel(record.status)}`}
      size="md"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose}>
            Close
          </Button>
          <Link
            href={`/users/${user.id}`}
            className="inline-flex items-center justify-center rounded-xl bg-[#6D4FD3] px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-[#5B3FBD]"
          >
            Open full profile
          </Link>
        </>
      }
    >
      <div className="space-y-4">
        <div className="flex items-center gap-3 rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] p-3.5">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-[#E9E2FB] bg-[#F4F0FD] text-sm font-bold text-[#6D4FD3]">
            {getInitials(record.full_name)}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-[#0F1222]">
              {record.full_name}
            </p>
            <p className="truncate text-xs text-[#5B607A]">{record.email}</p>
          </div>
        </div>

        {error && (
          <InlineAlert tone="error" title="Some details may be out of date">
            {error.message}
          </InlineAlert>
        )}

        <dl className="divide-y divide-[#E3E1F1]/60 overflow-hidden rounded-xl border border-[#E3E1F1]">
          {rows.map((row) => (
            <div
              key={row.label}
              className="flex items-start justify-between gap-4 px-3.5 py-2.5"
            >
              <dt className="shrink-0 text-xs font-medium text-[#5B607A]">
                {row.label}
              </dt>
              <dd className="text-right text-xs font-medium text-[#0F1222]">
                {row.value}
              </dd>
            </div>
          ))}
        </dl>

        {detail?.deactivation_reason && (
          <div className="rounded-xl border border-rose-200 bg-rose-50/60 px-3.5 py-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-rose-700">
              Deactivation reason
            </p>
            <p className="mt-1 text-xs text-rose-900">
              {detail.deactivation_reason}
            </p>
          </div>
        )}
      </div>
    </Modal>
  );
}
