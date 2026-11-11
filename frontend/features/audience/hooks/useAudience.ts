"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { getAudienceMemberApi, getAudienceStatsApi, listAudienceApi } from "@/api/audience";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type {
  AudienceMemberParams,
  AudienceStats,
  PaginatedAudience,
} from "@/types/audience";

interface AudienceListResult {
  key: string;
  data?: PaginatedAudience;
  stats?: AudienceStats;
  error?: ParsedApiError;
}

/**
 * Loads the paginated audience list and header summary counts in parallel.
 * Results are keyed by request parameters so stale responses can never
 * overwrite newer ones.
 */
export function useAudienceList(
  params: AudienceMemberParams,
  options: { onOutOfRange?: () => void } = {}
) {
  const { onOutOfRange } = options;
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<AudienceListResult | null>(null);

  const requestKey = useMemo(
    () => JSON.stringify({ ...params, refreshKey }),
    [params, refreshKey]
  );

  useEffect(() => {
    let isActive = true;

    Promise.all([
      listAudienceApi(params),
      getAudienceStatsApi(),
    ])
      .then(([data, stats]) => {
        if (!isActive) return;
        setResult({ key: requestKey, data, stats });
        const page = params.page ?? 1;
        if (page > 1 && data.results.length === 0 && data.count > 0) {
          onOutOfRange?.();
        }
      })
      .catch((error: unknown) => {
        if (!isActive) return;
        setResult({ key: requestKey, error: parseApiError(error) });
      });

    return () => {
      isActive = false;
    };
  }, [params, requestKey, onOutOfRange]);

  const current = result?.key === requestKey ? result : null;

  const refresh = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  return {
    data: current?.data ?? null,
    stats: current?.stats ?? null,
    isLoading: current === null,
    isRefreshing: current === null && result !== null,
    error: current?.error ?? null,
    refresh,
  };
}

interface AudienceDetailResult {
  key: string;
  data?: import("@/types/audience").AudienceMember;
  error?: ParsedApiError;
}

/** Loads a single audience member's full record. */
export function useAudienceDetail(id: string | number) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<AudienceDetailResult | null>(null);
  const requestKey = `${id}:${refreshKey}`;

  useEffect(() => {
    let isActive = true;

    getAudienceMemberApi(id)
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
    member: current?.data ?? null,
    isLoading: current === null,
    error: current?.error ?? null,
    refresh,
  };
}
