"use client";

import { useCallback, useEffect, useState } from "react";

import { getCampaignApi } from "@/api/campaigns";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { Campaign } from "@/types/campaigns";

interface CampaignDetailResult {
  key: string;
  data?: Campaign;
  error?: ParsedApiError;
}

/** Loads a single campaign's detail, keyed to reject stale responses. */
export function useCampaign(id: string | number | null) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<CampaignDetailResult | null>(null);
  const requestKey = `${id}:${refreshKey}`;

  useEffect(() => {
    if (!id) return;
    let isActive = true;

    getCampaignApi(id)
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
    campaign: current?.data ?? null,
    isLoading: current === null && id != null,
    error: current?.error ?? null,
    refresh,
  };
}
