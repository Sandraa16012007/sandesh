"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  getAudienceImportJobApi,
  listAudienceImportErrorsApi,
  listAudienceImportJobsApi,
} from "@/api/audience";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type {
  ImportJob,
  ImportJobParams,
  ImportJobStatus,
  PaginatedImportJobs,
  PaginatedImportRowErrors,
} from "@/types/audience";

const TERMINAL_STATUSES: ImportJobStatus[] = [
  "COMPLETED",
  "COMPLETED_WITH_ERRORS",
  "FAILED",
];

export function isImportStatusTerminal(status: ImportJobStatus | undefined): boolean {
  return Boolean(status && TERMINAL_STATUSES.includes(status));
}

interface ImportJobResult {
  jobId: string;
  key: string;
  data?: ImportJob;
  error?: ParsedApiError;
}

/**
 * Loads one import job and polls every 2 s until it reaches a terminal state.
 *
 * Polling stops for COMPLETED, COMPLETED_WITH_ERRORS and FAILED. If a status
 * request fails, polling stops and the caller can retry with `refresh()`
 * without uploading the file again.
 */
export function useImportJob(jobId: number | string | null) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<ImportJobResult | null>(null);
  const jobKey = jobId === null ? null : String(jobId);
  const requestKey = jobKey === null ? null : `${jobKey}:${refreshKey}`;

  useEffect(() => {
    if (jobId === null) return;

    const targetJobId = String(jobId);
    const targetKey = `${targetJobId}:${refreshKey}`;
    let isActive = true;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const load = () => {
      getAudienceImportJobApi(jobId)
        .then((data) => {
          if (!isActive) return;
          setResult({ jobId: targetJobId, key: targetKey, data });
          if (!isImportStatusTerminal(data.status)) {
            timer = setTimeout(load, 2000);
          }
        })
        .catch((error: unknown) => {
          if (!isActive) return;
          setResult({
            jobId: targetJobId,
            key: targetKey,
            error: parseApiError(error),
          });
        });
    };

    load();

    return () => {
      isActive = false;
      if (timer) clearTimeout(timer);
    };
  }, [jobId, refreshKey]);

  const sameJob = result && result.jobId === jobKey ? result : null;
  const current = sameJob && sameJob.key === requestKey ? sameJob : null;

  const refresh = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  return {
    job: current?.data ?? sameJob?.data ?? null,
    isLoading: jobKey !== null && current === null,
    isPolling: Boolean(
      current?.data && !isImportStatusTerminal(current.data.status)
    ),
    error: current?.error ?? sameJob?.error ?? null,
    refresh,
  };
}

interface ImportHistoryResult {
  key: string;
  data?: PaginatedImportJobs;
  error?: ParsedApiError;
}

/** Paginated import history with an optional status filter. */
export function useImportHistory(params: ImportJobParams) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<ImportHistoryResult | null>(null);

  const requestKey = useMemo(
    () => JSON.stringify({ ...params, refreshKey }),
    [params, refreshKey]
  );

  useEffect(() => {
    let isActive = true;

    listAudienceImportJobsApi(params)
      .then((data) => {
        if (!isActive) return;
        setResult({ key: requestKey, data });
      })
      .catch((error: unknown) => {
        if (!isActive) return;
        setResult({ key: requestKey, error: parseApiError(error) });
      });

    return () => {
      isActive = false;
    };
  }, [params, requestKey]);

  const current = result?.key === requestKey ? result : null;
  const refresh = useCallback(() => setRefreshKey((key) => key + 1), []);

  return {
    data: current?.data ?? null,
    isLoading: current === null,
    error: current?.error ?? null,
    refresh,
  };
}

interface ImportErrorsResult {
  key: string;
  data?: PaginatedImportRowErrors;
  error?: ParsedApiError;
}

/** Paginated row-level errors for one import job. */
export function useImportRowErrors(
  jobId: number | string,
  page: number,
  pageSize: number
) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<ImportErrorsResult | null>(null);
  const requestKey = `${jobId}:${page}:${pageSize}:${refreshKey}`;

  useEffect(() => {
    let isActive = true;

    listAudienceImportErrorsApi(jobId, { page, page_size: pageSize })
      .then((data) => {
        if (!isActive) return;
        setResult({ key: requestKey, data });
      })
      .catch((error: unknown) => {
        if (!isActive) return;
        setResult({ key: requestKey, error: parseApiError(error) });
      });

    return () => {
      isActive = false;
    };
  }, [jobId, page, pageSize, requestKey]);

  const current = result?.key === requestKey ? result : null;
  const refresh = useCallback(() => setRefreshKey((key) => key + 1), []);

  return {
    data: current?.data ?? null,
    isLoading: current === null,
    error: current?.error ?? null,
    refresh,
  };
}
