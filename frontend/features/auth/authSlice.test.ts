import { describe, expect, it } from "vitest";
import {
  clearAuth,
  setAccessToken,
  setAuthTokens,
  setUser,
  authSlice,
} from "./authSlice";

function initial(): ReturnType<typeof authSlice.reducer> {
  return authSlice.reducer(undefined, { type: "@@init" });
}

describe("authSlice session status", () => {
  it("starts in the initializing state", () => {
    const state = initial();
    expect(state.status).toBe("initializing");
    expect(state.isAuthenticated).toBe(false);
    expect(state.accessToken).toBeNull();
    expect(state.user).toBeNull();
  });

  it("setAccessToken moves to authenticated", () => {
    let state = initial();
    state = authSlice.reducer(state, setAccessToken("access_token_123"));
    expect(state.status).toBe("authenticated");
    expect(state.isAuthenticated).toBe(true);
    expect(state.accessToken).toBe("access_token_123");
  });

  it("setAuthTokens authenticates with user and permissions", () => {
    const state = authSlice.reducer(
      initial(),
      setAuthTokens({
        accessToken: "access_token_123",
        user: {
          id: 1,
          email: "admin@sandesh.gov.in",
          full_name: "Admin User",
          role: "ADMIN",
          status: "ACTIVE",
          permissions: ["dashboard.view", "users.manage"],
        },
      })
    );
    expect(state.status).toBe("authenticated");
    expect(state.isAuthenticated).toBe(true);
    expect(state.user?.permissions).toContain("users.manage");
    expect(state.isBootstrapped).toBe(true);
  });

  it("setUser marks authenticated", () => {
    const state = authSlice.reducer(
      initial(),
      setUser({
        id: 2,
        email: "mgr@sandesh.gov.in",
        full_name: "Manager User",
        role: "CAMPAIGN_MANAGER",
        status: "ACTIVE",
        permissions: ["audience.view"],
      })
    );
    expect(state.status).toBe("authenticated");
    expect(state.isAuthenticated).toBe(true);
    expect(state.user?.role).toBe("CAMPAIGN_MANAGER");
  });

  it("clearAuth ends in the unauthenticated state (terminal, bootstrapped)", () => {
    const authenticated = authSlice.reducer(
      initial(),
      setAuthTokens({ accessToken: "tok", user: { id: 1, email: "a@x.in", full_name: "A", role: "ADMIN", status: "ACTIVE", permissions: [] } })
    );
    expect(authenticated.status).toBe("authenticated");

    const state = authSlice.reducer(authenticated, clearAuth());
    expect(state.status).toBe("unauthenticated");
    expect(state.isAuthenticated).toBe(false);
    expect(state.accessToken).toBeNull();
    expect(state.user).toBeNull();
    // Bootstrapped stays true: initialization finished, result = no session.
    expect(state.isBootstrapped).toBe(true);
  });
});
