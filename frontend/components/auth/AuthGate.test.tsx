import React from "react";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { configureStore } from "@reduxjs/toolkit";
import { AuthGate } from "./AuthGate";
import { setAccessToken, setAuthTokens, clearAuth } from "@/features/auth/authSlice";
import authReducer from "@/features/auth/authSlice";
import { router, usePathname } from "@/test/setup";

const mockedUsePathname = vi.mocked(usePathname);

const Children = () => <div data-testid="authgate-children">protected content</div>;

function renderGate(userPermissions: string[] | null, pathname: string) {
  mockedUsePathname.mockReturnValue(pathname);
  const store = configureStore({ reducer: { auth: authReducer } });
  if (userPermissions !== null) {
    store.dispatch(
      setAuthTokens({
        accessToken: "access_token",
        user: {
          id: 1,
          email: "user@sandesh.gov.in",
          full_name: "Test User",
          role: "ADMIN",
          status: "ACTIVE",
          permissions: userPermissions,
        },
      })
    );
  } else {
    store.dispatch(clearAuth());
  }
  return {
    store,
    ...render(
      <Provider store={store}>
        <AuthGate permission="users.manage"><Children /></AuthGate>
      </Provider>
    ),
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  router.replace.mockClear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("AuthGate", () => {
  it("renders the loader and reveals nothing while initializing", () => {
    const store = configureStore({ reducer: { auth: authReducer } });
    // Fresh store: status === "initializing".
    render(
      <Provider store={store}>
        <AuthGate permission="users.manage"><Children /></AuthGate>
      </Provider>
    );
    expect(screen.getByText(/Verifying workspace session/)).toBeInTheDocument();
    expect(screen.queryByTestId("authgate-children")).not.toBeInTheDocument();
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("redirects unauthenticated users to login with the return URL", () => {
    renderGate(null, "/dashboard");
    expect(screen.queryByTestId("authgate-children")).not.toBeInTheDocument();
    expect(router.replace).toHaveBeenCalledWith("/login?next=%2Fdashboard");
  });

  it("keeps unauthenticated users out of other protected routes", () => {
    renderGate(null, "/users");
    expect(router.replace).toHaveBeenCalledWith("/login?next=%2Fusers");
  });

  it("does not redirect to /403 while the profile is still loading after a token refresh", () => {
    mockedUsePathname.mockReturnValue("/users");
    const store = configureStore({ reducer: { auth: authReducer } });
    // Bootstrap order: access token arrives before /auth/me returns.
    store.dispatch(setAccessToken("access_token"));

    render(
      <Provider store={store}>
        <AuthGate permission="users.manage"><Children /></AuthGate>
      </Provider>
    );

    expect(screen.getByText(/Verifying workspace session/)).toBeInTheDocument();
    expect(screen.queryByTestId("authgate-children")).not.toBeInTheDocument();
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("renders children when the user has the required permission", () => {
    renderGate(["users.manage", "dashboard.view"], "/users");
    expect(screen.getByTestId("authgate-children")).toBeInTheDocument();
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("redirects to /403 when the user lacks the route permission", () => {
    renderGate(["dashboard.view", "audience.view"], "/users");
    expect(screen.queryByTestId("authgate-children")).not.toBeInTheDocument();
    expect(router.replace).toHaveBeenCalledWith("/403");
  });

  it("does not redirect when no permission is required for the route", () => {
    const store = configureStore({ reducer: { auth: authReducer } });
    store.dispatch(
      setAuthTokens({
        accessToken: "access_token",
        user: { id: 1, email: "u@x.in", full_name: "U", role: "ADMIN", status: "ACTIVE", permissions: ["dashboard.view"] },
        })
    );
    mockedUsePathname.mockReturnValue("/dashboard");
    render(
      <Provider store={store}>
        <AuthGate><Children /></AuthGate>
      </Provider>
    );
    expect(screen.getByTestId("authgate-children")).toBeInTheDocument();
  });

  it("clearing auth mid-session redirects to login", async () => {
    const { store } = renderGate(["users.manage"], "/users");
    expect(screen.getByTestId("authgate-children")).toBeInTheDocument();
    store.dispatch(clearAuth());
    await vi.waitFor(() => {
      expect(router.replace).toHaveBeenCalledWith("/login?next=%2Fusers");
    });
    expect(screen.queryByTestId("authgate-children")).not.toBeInTheDocument();
  });
});
