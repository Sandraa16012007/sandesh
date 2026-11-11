"use client";

import React from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import {
  ChevronRightIcon,
  FileTextIcon,
  RefreshIcon,
  UploadCloudIcon,
} from "@/components/icons";
import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { ErrorState } from "@/features/users/components/table-states";
import { usePermission } from "@/hooks";
import { useImportJob } from "../hooks/useAudienceImports";
import { formatDateTime } from "../utils";
import { ImportErrorTable } from "./import-error-table";
import { ImportStatusBadge } from "./import-status-badge";
import {
  ImportCountsGrid,
  ImportOutcomeAlert,
  ImportProgressBar,
} from "./import-summary";

export function ImportJobDetailView({ jobId }: { jobId: string }) {
  const { job, isLoading, error, refresh } = useImportJob(jobId);
  const canViewErrors = usePermission("audience.import");

  return (
    <AppShell
      title="Import job"
      breadcrumb="Workspace / Audience / Import history / Job"
    >
      <div className="space-y-6 pb-12">
        <Link
          href="/audience/imports"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#5B607A] transition-colors hover:text-[#6D4FD3]"
        >
          <ChevronRightIcon size={14} className="rotate-180" />
          Back to import history
        </Link>

        {isLoading && !job && <JobSkeleton />}

        {!isLoading && error && !job && (
          <div className="rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
            <ErrorState
              title={
                error.status === 404
                  ? "Import job not found"
                  : "Import job could not be loaded"
              }
              message={error.message}
              onRetry={refresh}
            />
          </div>
        )}

        {job && (
          <>
            <div className="flex flex-col gap-4 rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between sm:p-6">
              <div className="flex min-w-0 items-center gap-3.5">
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-[#F4F0FD] text-[#6D4FD3]">
                  <FileTextIcon size={22} />
                </span>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="truncate text-xl font-bold tracking-tight text-[#0F1222]">
                      {job.file_name}
                    </h1>
                    <ImportStatusBadge status={job.status} />
                  </div>
                  <p className="mt-1 text-xs text-[#5B607A]">
                    Job #{job.id} · uploaded by{" "}
                    {job.uploaded_by_name || "Unknown"} ·{" "}
                    {formatDateTime(job.created_at)}
                  </p>
                </div>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                <Button type="button" variant="outline" onClick={refresh}>
                  <RefreshIcon size={15} />
                  Refresh status
                </Button>
                <Can permission="audience.import">
                  <Link
                    href="/audience/import"
                    className="inline-flex items-center gap-2 rounded-xl bg-[#6D4FD3] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#5B3FBD]"
                  >
                    <UploadCloudIcon size={16} />
                    Import another file
                  </Link>
                </Can>
              </div>
            </div>

            {error && (
              <InlineAlert tone="error" title="Status may be out of date">
                {error.message}
              </InlineAlert>
            )}

            <section className="space-y-5 rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs sm:p-6">
              <div aria-live="polite" className="space-y-5">
                <ImportProgressBar job={job} label="Import progress" />
                <ImportCountsGrid job={job} />
                <ImportOutcomeAlert job={job} />
              </div>

              <dl className="grid grid-cols-1 gap-x-8 gap-y-3 border-t border-[#E3E1F1]/70 pt-5 text-xs sm:grid-cols-2">
                <DetailRow label="Consent source" value={job.consent_source || "—"} />
                <DetailRow
                  label="Consent confirmed"
                  value={job.consent_confirmed ? "Yes" : "No"}
                />
                <DetailRow
                  label="Rows processed"
                  value={job.processed_rows.toLocaleString("en-IN")}
                />
                <DetailRow
                  label="Total rows"
                  value={job.total_rows.toLocaleString("en-IN")}
                />
                <DetailRow label="Started" value={formatDateTime(job.started_at)} />
                <DetailRow label="Finished" value={formatDateTime(job.finished_at)} />
              </dl>
            </section>

            {(job.error_count > 0 || job.duplicate_count > 0) &&
              (canViewErrors ? (
                <ImportErrorTable key={job.id} job={job} />
              ) : (
                <InlineAlert tone="info" title="Error details are restricted">
                  {job.error_count.toLocaleString("en-IN")} invalid rows and{" "}
                  {job.duplicate_count.toLocaleString("en-IN")} duplicates were
                  reported. An Administrator can download the error report.
                </InlineAlert>
              ))}
          </>
        )}
      </div>
    </AppShell>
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
    <div className="flex items-start justify-between gap-4 rounded-lg bg-[#FAF9FD] px-3.5 py-2.5">
      <dt className="shrink-0 font-medium text-[#5B607A]">{label}</dt>
      <dd className="text-right font-semibold text-[#0F1222]">{value || "—"}</dd>
    </div>
  );
}

function JobSkeleton() {
  return (
    <div className="space-y-6">
      <div className="h-24 animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
      <div className="h-56 animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
    </div>
  );
}
