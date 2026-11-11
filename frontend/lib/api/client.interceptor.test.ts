import { describe, expect, it, vi, beforeEach } from "vitest";
import axios, { InternalAxiosRequestConfig } from "axios";
import { store } from "@/lib/store";
import { clearAuth, setAccessToken } from "@/features/auth/authSlice";

type InterceptorHandler = {
  fulfilled?: (value: unknown) => unknown;
  rejected?: (error: unknown) => Promise<unknown>;
};

type MockedInstance = {
  mockClear: () => void;
  mock: { calls: Array<[{ headers: Record<string, string> }]> };
  post: ReturnType<typeof vi.fn>;
};

const { responseHandlers, instanceMock } = vi.hoisted(() => {
  const handlers: InterceptorHandler[] = [];
  const fn = Object.assign(
    vi.fn((config) => Promise.resolve({ data: "retried", config })),
    {
      post: vi.fn(),
      interceptors: {
        request: { use: vi.fn() },
        response: {
          use: vi.fn((fulfilled: (v: unknown) => unknown, rejected: (e: unknown) => Promise<unknown>) => {
            handlers.push({ fulfilled, rejected });
          }),
        },
      },
    }
  );
  return { responseHandlers: handlers, instanceMock: fn };
});

vi.mock("axios", () => {
  const postMock = vi.fn();
  return {
    default: {
      create: vi.fn(() => instanceMock),
      post: postMock,
      __responseHandlers: responseHandlers,
      __instance: instanceMock,
    },
  };
});

// Import client after axios mock is configured so interceptors register on instanceMock
await import("@/api/client");

const mockedAxios = axios as unknown as {
  post: ReturnType<typeof vi.fn>;
  create: ReturnType<typeof vi.fn>;
  __responseHandlers: InterceptorHandler[];
  __instance: MockedInstance;
};

const instance = mockedAxios.__instance;

function make401Error(url: string) {
  return {
    isAxiosError: true,
    response: { status: 401, data: { error: { code: "token_not_valid" } } },
    config: { url, headers: {} as InternalAxiosRequestConfig["headers"], _retry: false },
  };
}

beforeEach(() => {
  vi.restoreAllMocks();
  mockedAxios.post.mockClear();
  instance.mockClear();
  // Reset the store so previous tests do not leak auth state.
  store.dispatch(clearAuth());
});

describe("axios 401 token-refresh interceptor", () => {
  it("refreshes once and retries the original request with the new access token", async () => {
    const rejected = mockedAxios.__responseHandlers[0].rejected!;
    mockedAxios.post.mockResolvedValue({ data: { access: "refreshed_access" } });
    const dispatchSpy = vi.spyOn(store, "dispatch");

    const error = make401Error("/users");
    const promise = rejected(error);

    // Exactly one refresh request, issued straight away.
    expect(mockedAxios.post).toHaveBeenCalledTimes(1);
    expect(mockedAxios.post).toHaveBeenCalledWith("/api/v1/auth/refresh", {}, { withCredentials: true });

    await promise;

    // The new token was stored in memory...
    expect(dispatchSpy).toHaveBeenCalledWith(setAccessToken("refreshed_access"));
    // ...and the original request was retried with it.
    const calls = instance.mock.calls.map((call) => call[0]);
    expect(calls.some((c) => c.headers.Authorization === "Bearer refreshed_access")).toBe(true);
    // Refresh goes through raw axios, never through apiClient (no recursive interception).
    expect(instance.post).not.toHaveBeenCalled();
  });

  it("dedupes concurrent 401s behind a single in-flight refresh", async () => {
    const rejected = mockedAxios.__responseHandlers[0].rejected!;
    mockedAxios.post.mockResolvedValue({ data: { access: "concurrent_token" } });

    const p1 = rejected(make401Error("/users"));
    expect(mockedAxios.post).toHaveBeenCalledTimes(1);
    const p2 = rejected(make401Error("/audience"));
    expect(mockedAxios.post).toHaveBeenCalledTimes(1); // no second refresh

    await Promise.all([p1, p2]);
    expect(mockedAxios.post).toHaveBeenCalledTimes(1);

    // Both original requests were retried with the refreshed token.
    const authHeaders = instance.mock.calls.map((call) => call[0].headers.Authorization);
    expect(authHeaders.filter((h: string) => h === "Bearer concurrent_token")).toHaveLength(2);
  });

  it("clears auth and rejects when refresh fails", async () => {
    const rejected = mockedAxios.__responseHandlers[0].rejected!;
    mockedAxios.post.mockRejectedValueOnce(new Error("refresh failed"));
    const dispatchSpy = vi.spyOn(store, "dispatch");

    await expect(rejected(make401Error("/users"))).rejects.toBeDefined();
    expect(dispatchSpy).toHaveBeenCalledWith(clearAuth());
  });

  it("never intercepts or refreshes refresh-endpoint requests (no recursion)", async () => {
    const rejected = mockedAxios.__responseHandlers[0].rejected!;
    const refreshError = {
      isAxiosError: true,
      response: { status: 401, data: { error: { code: "token_not_valid" } } },
      config: { url: "/api/v1/auth/refresh", headers: {} as InternalAxiosRequestConfig["headers"], _retry: false },
    };

    await expect(rejected(refreshError)).rejects.toBe(refreshError);
    expect(mockedAxios.post).not.toHaveBeenCalled();
  });
});
