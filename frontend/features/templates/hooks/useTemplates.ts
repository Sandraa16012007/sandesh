"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { listTemplatesApi } from "@/api/templates";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { PaginatedTemplate, TemplateParams } from "@/types/templates";

interface TemplatesListResult {
  key: string;
  data?: PaginatedTemplate;
  error?: ParsedApiError;
}

export function useTemplates(params: TemplateParams = {}) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<TemplatesListResult | null>(null);

  const requestKey = useMemo(
    () => JSON.stringify({ ...params, refreshKey }),
    [params, refreshKey]
  );

  useEffect(() => {
    let isActive = true;

    listTemplatesApi(params)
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
    templates: current?.data?.results ?? [],
    count: current?.data?.count ?? 0,
    next: current?.data?.next ?? null,
    previous: current?.data?.previous ?? null,
    isLoading: current === null,
    isRefreshing: current === null && result !== null,
    error: current?.error ?? null,
    refresh,
  };
}

