"use client";

import { useCallback, useEffect, useState } from "react";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";

/** Keep the last result while refreshing, but never show results for another request key. */
export function useDistributionResource<T>(key: string | null, load: (signal: AbortSignal) => Promise<T>, pollMs = 0) {
  const [result, setResult] = useState<{ key: string; data?: T; error?: ParsedApiError }>();
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    if (key === null) return;
    const requestKey = key;
    const controller = new AbortController();
    let pending = false;
    async function fetchResult() {
      if (pending || controller.signal.aborted) return;
      pending = true;
      try {
        const data = await load(controller.signal);
        if (!controller.signal.aborted) setResult({ key: requestKey, data });
      } catch (error) {
        if (!controller.signal.aborted) {
          setResult(previous => ({ key: requestKey, data: previous?.key === requestKey ? previous.data : undefined, error: parseApiError(error) }));
        }
      } finally {
        pending = false;
      }
    }
    void fetchResult();
    const timer = pollMs ? setInterval(() => { void fetchResult(); }, pollMs) : undefined;
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [key, load, pollMs, revision]);

  const current = result?.key === key ? result : undefined;
  return {
    data: current?.data, error: current?.error, loading: key !== null && !current,
    refresh: useCallback(() => setRevision(value => value + 1), []),
  };
}
