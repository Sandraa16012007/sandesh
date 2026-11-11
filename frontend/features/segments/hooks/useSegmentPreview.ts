"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { previewSegmentApi } from "@/api/segments";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import { useDebouncedValue } from "@/hooks";
import type { SegmentPreview, SegmentRules } from "@/types/segments";

interface PreviewResult {
  key: string;
  data?: SegmentPreview;
  error?: ParsedApiError;
}

/**
 * Debounced live preview of segment rules. Results are keyed by the rules
 * payload so stale responses can never overwrite newer ones.
 */
export function useSegmentPreview(rules: SegmentRules) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<PreviewResult | null>(null);

  // Debounce rapid rule changes at 400 ms (PRD 11.6).
  const debouncedRules = useDebouncedValue(rules, 400);

  const requestKey = useMemo(
    () => JSON.stringify({ rules: debouncedRules, refreshKey }),
    [debouncedRules, refreshKey]
  );

  useEffect(() => {
    let isActive = true;

    previewSegmentApi(debouncedRules)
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
  }, [debouncedRules, requestKey]);

  const current = result?.key === requestKey ? result : null;

  const refresh = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  return {
    preview: current?.data ?? null,
    isLoading: current === null,
    error: current?.error ?? null,
    refresh,
  };
}
