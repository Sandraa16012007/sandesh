import React, { StrictMode } from "react";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, cleanup, waitFor } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";
import authReducer from "@/features/auth/authSlice";
import { refreshAccessToken } from "@/api/client";
import { getMeApi } from "@/api/auth";
import { __resetSessionBootstrap } from "@/features/auth/session-bootstrap";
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

function renderBootstrap() {
  const store = configureStore({ reducer: { auth: authReducer } });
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
