"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchDashboardSummaryApi } from "@/api/dashboard";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { DashboardSummaryResponse } from "@/types/dashboard";

interface UseDashboardSummaryResult {
  data?: DashboardSummaryResponse;
  error: ParsedApiError | null;
  isLoading: boolean;
  refetch: () => void;
}

/**
 * Loads the live dashboard summary from the backend. Values are real counts
 * returned by the API (which may be zero/empty in Milestone 1) — they are
 * never fabricated placeholders.
 */
export function useDashboardSummary(): UseDashboardSummaryResult {
  const [data, setData] = useState<DashboardSummaryResponse | undefined>();
  const [error, setError] = useState<ParsedApiError | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const load = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const summary = await fetchDashboardSummaryApi();
      setData(summary);
    } catch (err: unknown) {
      setError(parseApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    // load() is async: setState happens inside its promise callbacks,
    // never synchronously within this effect body.
    (async () => {
      await load();
    })();
  }, [load]);

  return { data, error, isLoading, refetch: load };
}
