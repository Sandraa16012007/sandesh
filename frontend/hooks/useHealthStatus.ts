"use client";

import { useEffect, useCallback } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setHealthStatus, setHealthError } from "@/lib/store/slices/healthSlice";
import { fetchHealthStatus } from "@/api/health";

export function useHealthStatus(pollIntervalMs = 30000) {
  const dispatch = useAppDispatch();
  const { app, database, redis, lastChecked, errorMessage } = useAppSelector(
    (state) => state.health
  );

  const checkHealth = useCallback(async () => {
    try {
      const data = await fetchHealthStatus();
      if (data.status === "ok") {
        dispatch(
          setHealthStatus({
            app: "online",
            database: data.database === "ok" ? "connected" : "error",
            redis: data.redis === "ok" ? "healthy" : "error",
            lastChecked: new Date().toISOString(),
          })
        );
      } else {
        // Backend reached but reported degraded/unhealthy
        dispatch(
          setHealthStatus({
            app: "error",
            database: data.database === "ok" ? "connected" : "error",
            redis: data.redis === "ok" ? "healthy" : "error",
            lastChecked: new Date().toISOString(),
          })
        );
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Service unreachable";
      dispatch(setHealthError(msg));
    }
  }, [dispatch]);

  useEffect(() => {
    // Initial fetch on mount
    checkHealth();

    if (pollIntervalMs > 0) {
      const interval = setInterval(checkHealth, pollIntervalMs);
      return () => clearInterval(interval);
    }
  }, [checkHealth, pollIntervalMs]);

  const isLoading = app === "loading";

  return {
    app,
    database,
    redis,
    lastChecked,
    errorMessage,
    isLoading,
    refetch: checkHealth,
  };
}

