"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { listSegmentsApi } from "@/api/segments";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { PaginatedSegment, SegmentParams } from "@/types/segments";

interface SegmentsListResult {
  key: string;
  data?: PaginatedSegment;
  error?: ParsedApiError;
}

/**
 * Loads the paginated segment list. Results are keyed by request parameters so
 * stale responses can never overwrite newer ones.
 */
export function useSegments(params: SegmentParams = {}) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<SegmentsListResult | null>(null);

  const requestKey = useMemo(
    () => JSON.stringify({ ...params, refreshKey }),
    [params, refreshKey]
  );

  useEffect(() => {
    let isActive = true;

    listSegmentsApi(params)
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

  const refresh = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  return {
    data: current?.data ?? null,
    isLoading: current === null,
    isRefreshing: current === null && result !== null,
    error: current?.error ?? null,
    refresh,
  };
}
