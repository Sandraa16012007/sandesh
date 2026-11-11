"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/app-shell";
import { Can } from "@/components/auth";
import {
  ChevronRightIcon,
  FileTextIcon,
  PlusIcon,
  UploadCloudIcon,
} from "@/components/icons";
import { SelectField } from "@/features/users/components/form-controls";
import { Pagination } from "@/features/users/components/pagination";
import {
  EmptyState,
  ErrorState,
  TableSkeletonRows,
} from "@/features/users/components/table-states";
import { useImportHistory } from "../hooks/useAudienceImports";
import { formatDateTime } from "../utils";
import { ImportStatusBadge } from "./import-status-badge";
import type { ImportJobParams, ImportJobStatus } from "@/types/audience";

const PAGE_SIZE_OPTIONS = [10, 20, 50];
const COLUMN_COUNT = 7;

const STATUS_OPTIONS = [
  { value: "QUEUED", label: "Queued" },
  { value: "PROCESSING", label: "Processing" },
  { value: "COMPLETED", label: "Completed" },
  { value: "COMPLETED_WITH_ERRORS", label: "Completed with errors" },
  { value: "FAILED", label: "Failed" },
];

export function ImportHistoryView() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [status, setStatus] = useState<ImportJobStatus | "">("");

  const params = useMemo<ImportJobParams>(
    () => ({ page, page_size: pageSize, status }),
    [page, pageSize, status]
  );

  const { data, isLoading, error, refresh } = useImportHistory(params);
  const jobs = data?.results ?? [];
  const hasFilter = Boolean(status);

  return (
    <AppShell
      title="Import history"
      breadcrumb="Workspace / Audience / Import history"
    >
      <div className="space-y-6 pb-12">
        <Link
          href="/audience"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#5B607A] transition-colors hover:text-[#6D4FD3]"
        >
          <ChevronRightIcon size={14} className="rotate-180" />
          Back to audience
        </Link>

        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              Import history
            </h1>
            <p className="mt-1 text-sm text-[#5B607A]">
              Every CSV import with its result counts, progress and row errors.
            </p>
          </div>
          <Can permission="audience.import">
            <Link
              href="/audience/import"
              className="inline-flex shrink-0 items-center gap-2 self-start rounded-xl bg-[#6D4FD3] px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-[#5B3FBD] active:scale-95 sm:self-auto"
            >
              <PlusIcon size={17} strokeWidth={2.4} />
              Import CSV
            </Link>
          </Can>
        </div>

        <div className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
          <div className="flex flex-col gap-3 border-b border-[#E3E1F1]/70 p-4 sm:flex-row sm:items-end sm:justify-between sm:p-5">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#5B607A]">
                Filter
              </p>
              <div className="mt-2 w-full sm:w-64">
                <SelectField
                  aria-label="Filter imports by status"
                  placeholder="All statuses"
                  options={STATUS_OPTIONS}
                  value={status}
                  onChange={(event) => {
                    setStatus(event.target.value as ImportJobStatus | "");
                    setPage(1);
                  }}
                />
              </div>
            </div>
            {hasFilter && (
              <button
                type="button"
                onClick={() => {
                  setStatus("");
                  setPage(1);
                }}
                className="self-start text-xs font-semibold text-[#6D4FD3] underline-offset-4 transition-colors hover:text-[#5B3FBD] hover:underline sm:self-auto"
              >
                Clear filter
              </button>
            )}
          </div>

          {error && !data ? (
            <ErrorState
              title="Import history could not be loaded"
              message={error.message}
              onRetry={refresh}
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] text-left text-sm">
                <thead className="border-b border-[#E3E1F1]/70 bg-[#FAF9FD] text-[11px] uppercase tracking-wider text-[#5B607A]">
                  <tr>
                    <th className="px-4 py-3 font-semibold sm:px-6">File</th>
                    <th className="px-4 py-3 font-semibold">Status</th>
                    <th className="px-4 py-3 text-right font-semibold">Rows</th>
                    <th className="px-4 py-3 text-right font-semibold">Created</th>
                    <th className="px-4 py-3 text-right font-semibold">Duplicates</th>
                    <th className="px-4 py-3 text-right font-semibold">Errors</th>
                    <th className="px-4 py-3 font-semibold sm:px-6">Started</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E3E1F1]/60">
                  {isLoading && jobs.length === 0 ? (
                    <TableSkeletonRows rows={5} columns={COLUMN_COUNT} />
                  ) : jobs.length === 0 ? (
                    <tr>
                      <td colSpan={COLUMN_COUNT}>
                        <EmptyState
                          icon={UploadCloudIcon}
                          title={
                            hasFilter
                              ? "No imports match this status"
                              : "No imports yet"
                          }
                          description={
                            hasFilter
                              ? "Choose a different status to see other import jobs."
                              : "Start your first CSV import to add recipients in bulk."
                          }
                          action={
                            <Can permission="audience.import">
                              <Link
                                href="/audience/import"
                                className="inline-flex items-center gap-2 rounded-xl bg-[#6D4FD3] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#5B3FBD]"
                              >
                                Import CSV
                              </Link>
                            </Can>
                          }
                        />
                      </td>
                    </tr>
                  ) : (
                    jobs.map((job) => (
                      <tr
                        key={job.id}
                        className="transition-colors hover:bg-[#FAF9FD]"
                      >
                        <td className="px-4 py-3.5 sm:px-6">
                          <Link
                            href={`/audience/imports/${job.id}`}
                            className="flex min-w-0 items-center gap-2.5 group"
                          >
                            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F0FD] text-[#6D4FD3]">
                              <FileTextIcon size={15} />
                            </span>
                            <span className="min-w-0">
                              <span className="block truncate text-sm font-semibold text-[#0F1222] group-hover:text-[#6D4FD3]">
                                {job.file_name}
                              </span>
                              <span className="block text-[11px] text-[#5B607A]">
                                #{job.id} · {job.uploaded_by_name || "Unknown"}
                              </span>
                            </span>
                          </Link>
                        </td>
                        <td className="px-4 py-3.5">
                          <ImportStatusBadge status={job.status} />
                        </td>
                        <td className="px-4 py-3.5 text-right tabular-nums text-[#0F1222]">
                          {job.total_rows.toLocaleString("en-IN")}
                        </td>
                        <td className="px-4 py-3.5 text-right tabular-nums font-semibold text-emerald-700">
                          {job.created_count.toLocaleString("en-IN")}
                        </td>
                        <td className="px-4 py-3.5 text-right tabular-nums text-amber-700">
                          {job.duplicate_count.toLocaleString("en-IN")}
                        </td>
                        <td className="px-4 py-3.5 text-right tabular-nums text-rose-700">
                          {job.error_count.toLocaleString("en-IN")}
                        </td>
                        <td className="px-4 py-3.5 text-xs text-[#5B607A] sm:px-6">
                          {formatDateTime(job.started_at ?? job.created_at)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}

          <Pagination
            page={page}
            pageSize={pageSize}
            count={data?.count ?? 0}
            pageSizeOptions={PAGE_SIZE_OPTIONS}
            itemLabel="import jobs"
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setPage(1);
            }}
            disabled={isLoading}
          />
        </div>
      </div>
    </AppShell>
  );
}
