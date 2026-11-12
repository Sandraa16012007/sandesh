"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { listCampaignHistoryApi } from "@/api/campaigns";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { CampaignStatusLog } from "@/types/campaigns";

interface CampaignHistoryResult {
  key: string;
  data?: CampaignStatusLog[];
  count?: number;
  error?: ParsedApiError;
}

/** Loads a campaign's status timeline, keyed to reject stale responses. */
export function useCampaignHistory(
  id: string | number | null,
  params: { page?: number; page_size?: number } = {}
) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<CampaignHistoryResult | null>(null);
  const page = params.page;
  const pageSize = params.page_size;
  const requestKey = useMemo(
    () => JSON.stringify({ page, pageSize, refreshKey }),
    [page, pageSize, refreshKey]
  );

  useEffect(() => {
    if (!id) return;
    let isActive = true;

    listCampaignHistoryApi(id, { page, page_size: pageSize })
      .then((data) => {
        if (!isActive) return;
        setResult({
          key: requestKey,
          data: data.results,
          count: data.count,
        });
      })
      .catch((error: unknown) => {
        if (!isActive) return;
        setResult({ key: requestKey, error: parseApiError(error) });
      });

    return () => {
      isActive = false;
    };
  }, [id, page, pageSize, requestKey]);

  const current = result?.key === requestKey ? result : null;

  const refresh = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  return {
    logs: current?.data ?? [],
    count: current?.count ?? 0,
    isLoading: current === null && id != null,
    error: current?.error ?? null,
    refresh,
  };
}
