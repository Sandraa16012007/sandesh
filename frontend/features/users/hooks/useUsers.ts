"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { listUsersApi } from "@/api/users";
import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import type {
  PaginatedUsers,
  UserListParams,
  UserRole,
  UserStatus,
} from "@/types/users";

interface UseUsersOptions {
  page: number;
  pageSize: number;
  search: string;
  role: UserRole | "";
  status: UserStatus | "";
  /** Called when the current page no longer exists after filtering. */
  onOutOfRange?: () => void;
}

interface UsersResult {
  key: string;
  data?: PaginatedUsers;
  error?: ParsedApiError;
}

/**
 * Fetches the paginated user list from the backend.
 *
 * State is keyed by request parameters so a request can never overwrite a
 * newer result, and loading is derived from the key instead of being set
 * synchronously inside an effect.
 */
export function useUsers({
  page,
  pageSize,
  search,
  role,
  status,
  onOutOfRange,
}: UseUsersOptions) {
  const [refreshKey, setRefreshKey] = useState(0);
  const [result, setResult] = useState<UsersResult | null>(null);

  const trimmedSearch = search.trim();

  const requestKey = useMemo(
    () =>
      JSON.stringify({
        page,
        pageSize,
        search: trimmedSearch,
        role,
        status,
        refreshKey,
      }),
    [page, pageSize, trimmedSearch, role, status, refreshKey]
  );

  useEffect(() => {
    let isActive = true;

    const params: UserListParams = {
      page,
      page_size: pageSize,
    };
    if (trimmedSearch) params.search = trimmedSearch;
    if (role) params.role = role;
    if (status) params.status = status;

    listUsersApi(params)
      .then((data) => {
        if (!isActive) return;
        setResult({ key: requestKey, data });
        if (page > 1 && data.results.length === 0 && data.count > 0) {
          onOutOfRange?.();
        }
      })
      .catch((error: unknown) => {
        if (!isActive) return;
        const parsed = parseApiError(error);
        setResult({ key: requestKey, error: parsed });
        if (page > 1 && (parsed.status === 404 || parsed.code === "not_found")) {
          onOutOfRange?.();
        }
      });

    return () => {
      isActive = false;
    };
  }, [
    page,
    pageSize,
    trimmedSearch,
    role,
    status,
    requestKey,
    onOutOfRange,
  ]);

  const current = result?.key === requestKey ? result : null;
  const data = current?.data ?? result?.data ?? null;
  const error = current?.error ?? null;
  const isLoading = current === null;

  const refresh = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  return {
    data,
    isLoading,
    isRefreshing: isLoading && data !== null,
    error,
    refresh,
  };
}
