"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { listCampaignsApi } from "@/api/campaigns";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { CampaignParams, PaginatedCampaign } from "@/types/campaigns";

interface CampaignsListResult {
  key: string;
  data?: PaginatedCampaign;
  error?: ParsedApiError;
}

/**
 * Loads the paginated campaign list. Results are keyed by request parameters so
 * stale responses can never overwrite newer ones.
 */
export function useCampaigns(params: CampaignParams = {}) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<CampaignsListResult | null>(null);

  const requestKey = useMemo(
    () => JSON.stringify({ ...params, refreshKey }),
    [params, refreshKey]
  );

  useEffect(() => {
    let isActive = true;

    listCampaignsApi(params)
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
    campaigns: current?.data?.results ?? [],
    count: current?.data?.count ?? 0,
    next: current?.data?.next ?? null,
    previous: current?.data?.previous ?? null,
    isLoading: current === null,
    isRefreshing: current === null && result !== null,
    error: current?.error ?? null,
    refresh,
  };
}
