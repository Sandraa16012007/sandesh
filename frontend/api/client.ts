import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { store } from "@/lib/store";
import { setAccessToken, clearAuth } from "@/features/auth/authSlice";

export const apiClient = axios.create({
  baseURL: "/api/v1",
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
  withCredentials: true,
});

// Request interceptor: attach in-memory access token
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = store.getState().auth.accessToken;
    if (token && !config.headers.Authorization) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Concurrency control for silent token refresh
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (value?: unknown) => void;
  reject: (reason?: unknown) => void;
}> = [];

const processQueue = (error: unknown, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

/**
 * Single-flight refresh of the access token.
 *
 * Uses raw axios (never `apiClient`) so the refresh call can never be
 * intercepted by the 401 handler and recurse. Every caller — the response
 * interceptor and the session bootstrap — shares the same in-flight promise,
 * which guarantees the single-use refresh cookie is rotated exactly once.
 */
let refreshPromise: Promise<string> | null = null;

export function refreshAccessToken(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = axios
      .post<{ access: string }>(
        "/api/v1/auth/refresh",
        {},
        { withCredentials: true }
      )
      .then((response) => {
        const token = response.data.access;
        store.dispatch(setAccessToken(token));
        return token;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}

/** Test-only helper: forget any in-flight refresh so tests start clean. */
export function __resetRefreshState(): void {
  refreshPromise = null;
  isRefreshing = false;
  failedQueue = [];
}

// Response interceptor: on 401 with code token_not_valid, perform single in-flight refresh
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean;
    };

    const errData = error.response?.data as { error?: { code?: string } } | undefined;
    const isTokenInvalid =
      error.response?.status === 401 &&
      errData?.error?.code === "token_not_valid" &&
      !originalRequest.url?.includes("/auth/refresh") &&
      !originalRequest.url?.includes("/auth/login");

    if (isTokenInvalid && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return apiClient(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const newAccessToken = await refreshAccessToken();
        processQueue(null, newAccessToken);

        originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
        return apiClient(originalRequest);
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        store.dispatch(clearAuth());
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);
