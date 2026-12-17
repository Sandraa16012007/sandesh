import React, { StrictMode } from "react";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, cleanup, waitFor } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";
import authReducer from "@/features/auth/authSlice";
import { refreshAccessToken } from "@/api/client";
import { getMeApi } from "@/api/auth";
import { bootstrapSession, __resetSessionBootstrap } from "@/features/auth/session-bootstrap";
import { AuthBootstrap } from "./AuthBootstrap";

vi.mock("@/api/client", () => ({
  refreshAccessToken: vi.fn(),
}));

vi.mock("@/api/auth", () => ({
  getMeApi: vi.fn(),
}));

const refreshMock = vi.mocked(refreshAccessToken);
const meMock = vi.mocked(getMeApi);

const profile = {
  id: 1,
  email: "admin@sandesh.gov.in",
  full_name: "Admin User",
  role: "ADMIN" as const,
  status: "ACTIVE" as const,
  permissions: ["dashboard.view", "users.manage"],
};

function makeStore() {
  return configureStore({ reducer: { auth: authReducer } });
}

function renderBootstrap() {
  const store = makeStore();
  render(
    <Provider store={store}>
      <StrictMode>
        <AuthBootstrap>
          <div data-testid="app-content">app</div>
        </AuthBootstrap>
      </StrictMode>
    </Provider>
  );
  return store;
}

beforeEach(() => {
  vi.clearAllMocks();
  __resetSessionBootstrap();
});

afterEach(() => {
  cleanup();
});

describe("AuthBootstrap under StrictMode", () => {
  it("finishes initialization after the double effect invocation (no infinite loading)", async () => {
    refreshMock.mockResolvedValue("fresh_access_token");
    meMock.mockResolvedValue(profile);

    const store = renderBootstrap();

    await waitFor(() => {
      expect(store.getState().auth.status).toBe("authenticated");
    });

    expect(screen.getByTestId("app-content")).toBeInTheDocument();
    // StrictMode double-mount must not duplicate the refresh.
    expect(refreshMock).toHaveBeenCalledTimes(1);
    expect(meMock).toHaveBeenCalledTimes(1);
  });

  it("reaches the unauthenticated terminal state when refresh fails", async () => {
    refreshMock.mockRejectedValue(new Error("no cookie"));
    const store = renderBootstrap();

    await waitFor(() => {
      expect(store.getState().auth.status).toBe("unauthenticated");
    });
    expect(store.getState().auth.isBootstrapped).toBe(true);
  });

  it("does not re-bootstrap an already authenticated session", async () => {
    refreshMock.mockResolvedValue("fresh_access_token");
    meMock.mockResolvedValue(profile);

    const store = renderBootstrap();
    await waitFor(() => {
      expect(store.getState().auth.status).toBe("authenticated");
    });

    // A login or profile update after bootstrap must not trigger another refresh.
    expect(refreshMock).toHaveBeenCalledTimes(1);
  });
});

describe("session bootstrap", () => {
  it("restores an authenticated session on reload (access token was memory-only)", async () => {
    refreshMock.mockResolvedValue("fresh_access_token");
    meMock.mockResolvedValue(profile);
    const store = makeStore();

    await bootstrapSession(store.dispatch);

    const auth = store.getState().auth;
    expect(refreshMock).toHaveBeenCalledTimes(1);
    expect(meMock).toHaveBeenCalledTimes(1);
    expect(auth.status).toBe("authenticated");
    expect(auth.isAuthenticated).toBe(true);
    expect(auth.isBootstrapped).toBe(true);
    expect(auth.user?.permissions).toContain("users.manage");
  });

  it("ends in a terminal unauthenticated state when the refresh cookie is invalid", async () => {
    refreshMock.mockRejectedValue(new Error("401 refresh cookie invalid"));
    const store = makeStore();

    await bootstrapSession(store.dispatch);

    const auth = store.getState().auth;
    expect(auth.status).toBe("unauthenticated");
    expect(auth.isAuthenticated).toBe(false);
    expect(auth.isBootstrapped).toBe(true);
    expect(meMock).not.toHaveBeenCalled();
  });

  it("does not hang when the backend is unavailable", async () => {
    refreshMock.mockRejectedValue(new Error("ECONNREFUSED"));
    const store = makeStore();

    await expect(bootstrapSession(store.dispatch)).resolves.toBeUndefined();

    expect(store.getState().auth.status).toBe("unauthenticated");
    expect(store.getState().auth.isBootstrapped).toBe(true);
  });

  it("rejects the session when /auth/me refuses the user (deactivated/pending)", async () => {
    refreshMock.mockResolvedValue("fresh_access_token");
    meMock.mockRejectedValue(new Error("403 inactive user"));
    const store = makeStore();

    await bootstrapSession(store.dispatch);

    expect(store.getState().auth.status).toBe("unauthenticated");
    expect(store.getState().auth.accessToken).toBeNull();
  });

  it("shares one in-flight refresh across simultaneous bootstrap calls", async () => {
    let resolveRefresh!: (token: string) => void;
    refreshMock.mockReturnValue(
      new Promise<string>((resolve) => {
        resolveRefresh = resolve;
      })
    );
    meMock.mockResolvedValue(profile);
    const store = makeStore();

    const first = bootstrapSession(store.dispatch);
    const second = bootstrapSession(store.dispatch);
    const third = bootstrapSession(store.dispatch);

    // The single-use refresh cookie must be rotated exactly once.
    expect(refreshMock).toHaveBeenCalledTimes(1);

    resolveRefresh("shared_access_token");
    await Promise.all([first, second, third]);

    expect(refreshMock).toHaveBeenCalledTimes(1);
    expect(meMock).toHaveBeenCalledTimes(1);
    expect(store.getState().auth.status).toBe("authenticated");
  });
});
