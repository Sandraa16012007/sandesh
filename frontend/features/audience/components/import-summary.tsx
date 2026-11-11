"use client";

import React from "react";
import {
  AlertTriangleIcon,
  CheckCircleIcon,
  LoaderIcon,
  XCircleIcon,
} from "@/components/icons";
import type { ImportJob } from "@/types/audience";

export function ImportProgressBar({
  job,
  label = "Import progress",
}: {
  job: ImportJob;
  label?: string;
}) {
  const percent = Math.min(100, Math.max(0, job.progress_percent));
  const processing = job.status === "QUEUED" || job.status === "PROCESSING";

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-4 text-xs">
        <span className="font-medium text-[#0F1222]">{label}</span>
        <span className="tabular-nums text-[#5B607A]">
          {job.processed_rows.toLocaleString("en-IN")} of{" "}
          {job.total_rows.toLocaleString("en-IN")} rows · {percent}%
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-live="polite"
        className="h-2.5 w-full overflow-hidden rounded-full bg-[#F0EEF8]"
      >
        <div
          className={`h-full rounded-full transition-all duration-500 ${
            processing ? "bg-[#6D4FD3]" : "bg-emerald-500"
          }`}
          style={{ width: `${percent}%` }}
        />
      </div>
      {processing && (
        <p className="flex items-center gap-1.5 text-[11px] text-[#5B607A]">
          <LoaderIcon size={12} className="animate-spin" />
          Import is running. This page refreshes automatically every 2 seconds.
        </p>
      )}
    </div>
  );
}

export function ImportCountsGrid({ job }: { job: ImportJob }) {
  const cards = [
    {
      key: "total_rows",
      label: "Total rows",
      value: job.total_rows,
      className: "text-[#0F1222]",
    },
    {
      key: "created_count",
      label: "Created",
      value: job.created_count,
      className: "text-emerald-700",
    },
    {
      key: "duplicate_count",
      label: "Duplicates",
      value: job.duplicate_count,
      className: "text-amber-700",
    },
    {
      key: "error_count",
      label: "Errors",
      value: job.error_count,
      className: "text-rose-700",
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {cards.map((card) => (
        <div
          key={card.key}
          className="rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3.5 py-3"
        >
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#5B607A]">
            {card.label}
          </p>
          <p className={`mt-1 text-xl font-bold tabular-nums ${card.className}`}>
            {card.value.toLocaleString("en-IN")}
          </p>
        </div>
      ))}
    </div>
  );
}

export function ImportOutcomeAlert({ job }: { job: ImportJob }) {
  if (job.status === "FAILED") {
    return (
      <div
        role="alert"
        className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-900 sm:text-sm"
      >
        <XCircleIcon size={16} className="mt-0.5 shrink-0 text-rose-600" />
        <div>
          <p className="font-semibold">Import failed</p>
          <p className="mt-0.5">
            {job.failure_message ||
              "The import stopped unexpectedly. Rows from committed chunks remain saved."}
          </p>
        </div>
      </div>
    );
  }

  if (job.status === "COMPLETED_WITH_ERRORS") {
    return (
      <div
        role="status"
        className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 sm:text-sm"
      >
        <AlertTriangleIcon size={16} className="mt-0.5 shrink-0 text-amber-600" />
        <div>
          <p className="font-semibold">Completed with errors</p>
          <p className="mt-0.5">
            Valid rows were saved. Download the error report to review the rows
            that were skipped, fix them and import the corrected file.
          </p>
        </div>
      </div>
    );
  }

  if (job.status === "COMPLETED") {
    return (
      <div
        role="status"
        className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-900 sm:text-sm"
      >
        <CheckCircleIcon size={16} className="mt-0.5 shrink-0 text-emerald-600" />
        <div>
          <p className="font-semibold">Import completed</p>
          <p className="mt-0.5">
            {job.created_count.toLocaleString("en-IN")} audience members were
            added.
          </p>
        </div>
      </div>
    );
  }

  return null;
}
