"use client";

import { useCallback, useEffect, useState } from "react";

import { getSegmentApi } from "@/api/segments";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { Segment } from "@/types/segments";

interface SegmentDetailResult {
  key: string;
  data?: Segment;
  error?: ParsedApiError;
}

/** Loads a single segment's detail, keyed to reject stale responses. */
export function useSegment(id: string | number | null) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<SegmentDetailResult | null>(null);
  const requestKey = `${id}:${refreshKey}`;

  useEffect(() => {
    if (!id) return;
    let isActive = true;

    getSegmentApi(id)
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
  }, [id, requestKey]);

  const current = result?.key === requestKey ? result : null;

  const refresh = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  return {
    segment: current?.data ?? null,
    isLoading: current === null && id != null,
    error: current?.error ?? null,
    refresh,
  };
}
