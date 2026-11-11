"use client";

import React, { useCallback, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import { Button } from "@/components/ui/button";
import { ChevronRightIcon } from "@/components/icons";
import {
  activateAudienceMemberApi,
  deactivateAudienceMemberApi,
  deleteAudienceMemberApi,
  optOutAudienceMemberApi,
} from "@/api/audience";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { ErrorState } from "@/features/users/components/table-states";
import { useHasRole } from "@/hooks";
import { useAudienceDetail } from "../hooks/useAudience";
import { getGenderLabel } from "../constants";
import {
  formatConsentChannels,
  formatDate,
  formatDateTime,
  formatLocation,
  getInitials,
} from "../utils";
import {
  AudienceStatusBadge,
  ConsentBadge,
  OptOutBadge,
} from "./audience-badges";

interface Banner {
  tone: "success" | "error";
  title: string;
  message: string;
}

export function AudienceDetailView({ audienceId }: { audienceId: string }) {
  const router = useRouter();
  const isAdmin = useHasRole("ADMIN");
  const { member, isLoading, error, refresh } = useAudienceDetail(audienceId);
  const [banner, setBanner] = useState<Banner | null>(null);
  const [statusDialog, setStatusDialog] = useState<"activate" | "deactivate" | null>(
    null
  );
  const [optOutOpen, setOptOutOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const handleSuccess = useCallback(
    (title: string, message: string) => {
      setBanner({ tone: "success", title, message });
      refresh();
    },
    [refresh]
  );

  return (
    <AppShell title="Audience details" breadcrumb="Workspace / Audience / Details">
      <div className="space-y-6 pb-12">
        <Link
          href="/audience"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#5B607A] transition-colors hover:text-[#6D4FD3]"
        >
          <ChevronRightIcon size={14} className="rotate-180" />
          Back to audience
        </Link>

        {isLoading && !member && <DetailSkeleton />}

        {!isLoading && error && !member && (
          <div className="rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
            <ErrorState
              title={
                error.status === 404
                  ? "Audience member not found"
                  : "Audience member could not be loaded"
              }
              message={error.message}
              onRetry={refresh}
            />
          </div>
        )}

        {member && (
          <>
            {banner && (
              <div aria-live="polite">
                <InlineAlert
                  tone={banner.tone}
                  title={banner.title}
                  onDismiss={() => setBanner(null)}
                >
                  {banner.message}
                </InlineAlert>
              </div>
            )}

            {error && (
              <InlineAlert tone="error" title="Some details may be out of date">
                {error.message}
              </InlineAlert>
            )}

            <div className="flex flex-col gap-4 rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between sm:p-6">
              <div className="flex min-w-0 items-center gap-4">
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border-2 border-[#E9E2FB] bg-[#F4F0FD] text-lg font-bold text-[#6D4FD3]">
                  {getInitials(member.full_name)}
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="truncate text-xl font-bold tracking-tight text-[#0F1222]">
                      {member.full_name}
                    </h1>
                    <AudienceStatusBadge isActive={member.is_active} />
                    <ConsentBadge consentGiven={member.consent_given} />
                    <OptOutBadge isUnsubscribed={member.is_unsubscribed} />
                  </div>
                  <p className="mt-1 truncate text-sm text-[#5B607A]">
                    {member.email ?? member.phone ?? "No contact information"}
                    {member.email && member.phone ? ` · ${member.phone}` : ""}
                  </p>
                </div>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                <Can permission="audience.write">
                  <Link
                    href={`/audience/${member.id}/edit`}
                    className="inline-flex items-center justify-center rounded-xl border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
                  >
                    Edit
                  </Link>
                  <Button
                    type="button"
                    variant={member.is_active ? "danger" : "primary"}
                    onClick={() =>
                      setStatusDialog(member.is_active ? "deactivate" : "activate")
                    }
                  >
                    {member.is_active ? "Deactivate" : "Activate"}
                  </Button>
                  {!member.is_unsubscribed && (
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setOptOutOpen(true)}
                    >
                      Mark opted out
                    </Button>
                  )}
                </Can>
                {isAdmin && (
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => setDeleteOpen(true)}
                    className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
                  >
                    Delete
                  </Button>
                )}
              </div>
            </div>

            {!member.is_active && (
              <InlineAlert tone="info" title="Excluded from campaign audiences">
                Inactive members are retained for audit purposes but are not
                eligible for campaign selection.
              </InlineAlert>
            )}
            {member.is_unsubscribed && (
              <InlineAlert tone="info" title="This recipient has opted out">
                They will not receive any campaigns across any channel until a
                new consent is recorded.
              </InlineAlert>
            )}

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="space-y-6 lg:col-span-2">
                <DetailCard title="Personal Information">
                  <DetailRow label="Full name" value={member.full_name} />
                  <DetailRow
                    label="Date of birth"
                    value={
                      member.date_of_birth
                        ? `${formatDate(member.date_of_birth)}${
                            member.age !== null ? ` · ${member.age} years` : ""
                          }`
                        : "—"
                    }
                  />
                  <DetailRow label="Age" value={member.age ?? "—"} />
                  <DetailRow label="Gender" value={getGenderLabel(member.gender)} />
                </DetailCard>

                <DetailCard title="Contact Information">
                  <DetailRow label="Email address" value={member.email ?? "—"} />
                  <DetailRow label="Phone number" value={member.phone ?? "—"} />
                </DetailCard>

                <DetailCard title="Location">
                  <DetailRow label="State / UT" value={member.state?.name ?? "—"} />
                  <DetailRow label="District" value={member.district?.name ?? "—"} />
                  <DetailRow label="City / Town" value={member.city || "—"} />
                  <DetailRow label="Formatted location" value={formatLocation(member)} />
                </DetailCard>

                <DetailCard title="Professional Information">
                  <DetailRow label="Occupation" value={member.occupation?.name ?? "—"} />
                  <DetailRow label="Department" value={member.department?.name ?? "—"} />
                  <DetailRow label="Designation" value={member.designation || "—"} />
                  <DetailRow
                    label="Organization"
                    value={member.organization_name || "—"}
                  />
                </DetailCard>

                <DetailCard title="Language & Consent">
                  <DetailRow
                    label="Preferred language"
                    value={
                      member.preferred_language
                        ? `${member.preferred_language.name}${
                            member.preferred_language.native_name
                              ? ` (${member.preferred_language.native_name})`
                              : ""
                          }`
                        : "—"
                    }
                  />
                  <DetailRow
                    label="Consent status"
                    value={<ConsentBadge consentGiven={member.consent_given} />}
                  />
                  <DetailRow
                    label="Consented channels"
                    value={formatConsentChannels(member)}
                  />
                  <DetailRow
                    label="Consent source"
                    value={member.consent_source || "—"}
                  />
                  <DetailRow
                    label="Consent recorded"
                    value={formatDateTime(member.consent_recorded_at)}
                  />
                  <DetailRow
                    label="Opt-out status"
                    value={member.is_unsubscribed ? "Opted out" : "Not opted out"}
                  />
                  <DetailRow
                    label="Opted out at"
                    value={formatDateTime(member.unsubscribed_at)}
                  />
                </DetailCard>
              </div>

              <div className="space-y-6">
                <DetailCard title="Account Status">
                  <DetailRow
                    label="Status"
                    value={<AudienceStatusBadge isActive={member.is_active} />}
                  />
                  <DetailRow
                    label="Deactivated at"
                    value={formatDateTime(member.deactivated_at)}
                  />
                  <DetailRow label="Source" value={member.source === "CSV_IMPORT" ? "CSV import" : "Manual"} />
                  <DetailRow label="Added on" value={formatDateTime(member.created_at)} />
                  <DetailRow label="Last updated" value={formatDateTime(member.updated_at)} />
                </DetailCard>

                <DetailCard title="Engagement">
                  <DetailRow
                    label="Engagement score"
                    value={member.engagement_score ?? "Not available"}
                  />
                  <DetailRow
                    label="Last engaged"
                    value={formatDateTime(member.last_engaged_at)}
                  />
                  <p className="px-5 py-3 text-[11px] text-[#5B607A]">
                    Engagement metrics are placeholders populated once campaign
                    delivery analytics are available.
                  </p>
                </DetailCard>

                <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
                  <div className="border-b border-[#E3E1F1]/70 p-5">
                    <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
                      Record information
                    </h2>
                  </div>
                  <dl className="divide-y divide-[#E3E1F1]/60">
                    <DetailRow label="Record ID" value={`#${member.id}`} />
                    <DetailRow
                      label="Created by"
                      value={member.created_by ?? "System"}
                    />
                  </dl>
                </section>
              </div>
            </div>

            {statusDialog && (
              <ConfirmActionDialog
                title={
                  statusDialog === "activate"
                    ? "Activate this audience member?"
                    : "Deactivate this audience member?"
                }
                description={
                  statusDialog === "activate"
                    ? `${member.full_name} will be eligible for campaign selection if consent is recorded.`
                    : `${member.full_name} will be retained but excluded from campaign audiences.`
                }
                confirmLabel={statusDialog === "activate" ? "Activate" : "Deactivate"}
                variant={statusDialog === "activate" ? "primary" : "danger"}
                onClose={() => setStatusDialog(null)}
                onConfirm={async () => {
                  if (statusDialog === "activate") {
                    await activateAudienceMemberApi(member.id);
                  } else {
                    await deactivateAudienceMemberApi(member.id);
                  }
                }}
                onSuccess={() => {
                  const activated = statusDialog === "activate";
                  setStatusDialog(null);
                  handleSuccess(
                    activated ? "Audience member activated" : "Audience member deactivated",
                    activated
                      ? `${member.full_name} is active again.`
                      : `${member.full_name} has been deactivated.`
                  );
                }}
                errorTitle="Status could not be updated"
              />
            )}

            {optOutOpen && (
              <ConfirmActionDialog
                title="Mark this recipient as opted out?"
                description={`${member.full_name} will not receive any campaigns across any channel.`}
                confirmLabel="Mark opted out"
                variant="danger"
                onClose={() => setOptOutOpen(false)}
                onConfirm={async () => {
                  await optOutAudienceMemberApi(member.id);
                }}
                onSuccess={() => {
                  setOptOutOpen(false);
                  handleSuccess(
                    "Recipient opted out",
                    `${member.full_name} has been added to the global opt-out list.`
                  );
                }}
                errorTitle="Recipient could not be opted out"
              >
                <p className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs text-rose-700">
                  This applies immediately and blocks all channels. A recorded
                  consent from the recipient is required to reverse it.
                </p>
              </ConfirmActionDialog>
            )}

            {deleteOpen && (
              <ConfirmActionDialog
                title="Delete this audience member?"
                description={`${member.full_name} will be permanently removed. This cannot be undone.`}
                confirmLabel="Delete permanently"
                variant="danger"
                onClose={() => setDeleteOpen(false)}
                onConfirm={async () => {
                  await deleteAudienceMemberApi(member.id);
                }}
                onSuccess={() => {
                  setDeleteOpen(false);
                  router.push("/audience");
                  router.refresh();
                }}
                errorTitle="Audience member could not be deleted"
              >
                <p className="rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3.5 py-3 text-xs text-[#5B607A]">
                  Consider deactivating or marking the recipient opted out
                  instead to preserve the audit trail.
                </p>
              </ConfirmActionDialog>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}

function DetailCard({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="border-b border-[#E3E1F1]/70 p-5">
        <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
          {title}
        </h2>
      </div>
      <dl className="divide-y divide-[#E3E1F1]/60">{children}</dl>
    </section>
  );
}

function DetailRow({
  label,
  value,
}: {
  label: string;
  value: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-4 px-5 py-3">
      <dt className="shrink-0 text-xs font-medium text-[#5B607A]">{label}</dt>
      <dd className="text-right text-xs font-medium text-[#0F1222]">
        {value || "—"}
      </dd>
    </div>
  );
}

function DetailSkeleton() {
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4 rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
        <div className="h-14 w-14 animate-pulse rounded-full bg-[#F0EEF8]" />
        <div className="space-y-2">
          <div className="h-4 w-40 animate-pulse rounded-md bg-[#F0EEF8]" />
          <div className="h-3 w-56 animate-pulse rounded-md bg-[#F0EEF8]" />
        </div>
      </div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="h-72 animate-pulse rounded-2xl border border-[#E3E1F1] bg-white lg:col-span-2" />
        <div className="h-72 animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
      </div>
    </div>
  );
}
