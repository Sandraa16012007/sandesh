"use client";

import { useCallback, useEffect, useState } from "react";
import { getTemplateApi } from "@/api/templates";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { MessageTemplate } from "@/types/templates";

interface TemplateDetailResult {
  key: string;
  data?: MessageTemplate;
  error?: ParsedApiError;
}

export function useTemplate(id: number | string | null | undefined) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<TemplateDetailResult | null>(null);
  const requestKey = `${id}:${refreshKey}`;

  useEffect(() => {
    if (!id) return;
    let isActive = true;

    getTemplateApi(id)
      .then((data) => {
        if (!isActive) return;
        setResult({ key: requestKey, data });
      })
      .catch((err: unknown) => {
        if (!isActive) return;
        setResult({ key: requestKey, error: parseApiError(err) });
      });

    return () => {
      isActive = false;
    };
  }, [id, requestKey]);

  const current = result?.key === requestKey ? result : null;

  const refresh = useCallback(() => {
    setRefreshKey((k) => k + 1);
  }, []);

  return {
    template: current?.data ?? null,
    isLoading: current === null && id != null,
    error: current?.error ?? null,
    refresh,
  };
}
