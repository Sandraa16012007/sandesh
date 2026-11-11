"use client";

import React, { useState } from "react";
import { downloadAudienceImportErrorsApi } from "@/api/audience";
import { DownloadIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Pagination } from "@/features/users/components/pagination";
import { ErrorState, TableSkeletonRows } from "@/features/users/components/table-states";
import { parseApiError } from "@/lib/api-error";
import type { ImportJob } from "@/types/audience";
import { useImportRowErrors } from "../hooks/useAudienceImports";
import { downloadBlob } from "../utils";

const ERROR_PAGE_SIZE_OPTIONS = [10, 20, 50];

export function ImportErrorTable({ job }: { job: ImportJob }) {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const { data, isLoading, error, refresh } = useImportRowErrors(
    job.id,
    page,
    pageSize
  );

  const errors = data?.results ?? [];

  const handleDownload = async () => {
    setIsDownloading(true);
    setDownloadError(null);
    try {
      const blob = await downloadAudienceImportErrorsApi(job.id);
      downloadBlob(blob, `sandesh-import-${job.id}-errors.csv`);
    } catch (cause) {
      setDownloadError(parseApiError(cause).message);
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
      <div className="flex flex-col gap-3 border-b border-[#E3E1F1]/70 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold tracking-tight text-[#0F1222]">
            Row errors
          </h2>
          <p className="mt-0.5 text-xs text-[#5B607A]">
            {job.error_count.toLocaleString("en-IN")} invalid row
            {job.error_count === 1 ? "" : "s"} and{" "}
            {job.duplicate_count.toLocaleString("en-IN")} duplicate
            {job.duplicate_count === 1 ? "" : "s"} reported. Duplicates are
            counted separately from errors.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleDownload}
          isLoading={isDownloading}
        >
          <DownloadIcon size={15} />
          Download error report
        </Button>
      </div>

      {downloadError && (
        <p role="alert" className="border-b border-rose-200 bg-rose-50 px-5 py-2.5 text-xs text-rose-700">
          {downloadError}
        </p>
      )}

      {error && !data ? (
        <ErrorState
          title="Row errors could not be loaded"
          message={error.message}
          onRetry={refresh}
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="border-b border-[#E3E1F1]/70 bg-[#FAF9FD] text-[11px] uppercase tracking-wider text-[#5B607A]">
              <tr>
                <th className="px-4 py-3 font-semibold sm:px-6">Row</th>
                <th className="px-4 py-3 font-semibold">Field</th>
                <th className="px-4 py-3 font-semibold">Code</th>
                <th className="px-4 py-3 font-semibold sm:px-6">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E3E1F1]/60">
              {isLoading && errors.length === 0 ? (
                <TableSkeletonRows rows={4} columns={4} />
              ) : errors.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-6 py-10 text-center text-xs text-[#5B607A]">
                    No row errors were recorded for this import.
                  </td>
                </tr>
              ) : (
                errors.map((rowError) => (
                  <tr key={rowError.id} className="align-top">
                    <td className="px-4 py-3 font-semibold tabular-nums text-[#0F1222] sm:px-6">
                      {rowError.row_number.toLocaleString("en-IN")}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-[#5B607A]">
                      {rowError.field}
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-md bg-[#F4F0FD] px-1.5 py-0.5 font-mono text-[11px] text-[#6D4FD3]">
                        {rowError.error_code}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-[#0F1222] sm:px-6">
                      {rowError.message}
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
        pageSizeOptions={ERROR_PAGE_SIZE_OPTIONS}
        itemLabel="row errors"
        onPageChange={setPage}
        onPageSizeChange={(size) => {
          setPageSize(size);
          setPage(1);
        }}
        disabled={isLoading}
      />
    </section>
  );
}
