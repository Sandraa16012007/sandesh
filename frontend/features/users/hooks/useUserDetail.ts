"use client";

import { useCallback, useEffect, useState } from "react";
import { getUserApi } from "@/api/users";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type { UserDetail } from "@/types/users";

interface UserDetailResult {
  key: string;
  data?: UserDetail;
  error?: ParsedApiError;
}

/** Loads a single user's detail record by id. */
export function useUserDetail(id: string | number) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<UserDetailResult | null>(null);

  const requestKey = `${id}:${refreshKey}`;

  useEffect(() => {
    let isActive = true;

    getUserApi(id)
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
    user: current?.data ?? null,
    isLoading: current === null,
    error: current?.error ?? null,
    refresh,
  };
}
