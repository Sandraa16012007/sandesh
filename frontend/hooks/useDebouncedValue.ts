"use client";

import { useEffect, useState } from "react";

/**
 * Debounces a rapidly changing value (e.g. a search input).
 * Defaults to 400 ms, matching the PRD guidance for search inputs.
 */
export function useDebouncedValue<T>(value: T, delayMs = 400): T {
  const [debouncedValue, setDebouncedValue] = useState<T>(value);

  useEffect(() => {
    const timeout = setTimeout(() => setDebouncedValue(value), delayMs);
    return () => clearTimeout(timeout);
  }, [value, delayMs]);

  return debouncedValue;
}
