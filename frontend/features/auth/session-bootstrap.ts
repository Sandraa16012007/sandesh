import type { AppDispatch } from "@/lib/store";
import { clearAuth, setBootstrapped, setUser } from "@/features/auth/authSlice";
import { refreshAccessToken } from "@/api/client";
import { getMeApi } from "@/api/auth";

/**
 * Module-level single-flight session bootstrap.
 *
 * The bootstrap must be idempotent: React StrictMode mounts effects twice,
 * multiple route transitions can mount several AuthGate consumers, and the
 * axios interceptor may trigger a refresh at the same time. Sharing one
 * promise guarantees the single-use refresh cookie is rotated exactly once
 * and that no caller can cancel the dispatch for another.
 *
 * The promise is never tied to a component lifecycle: it always resolves to a
 * terminal auth state (`authenticated` via setUser, or `unauthenticated` via
 * clearAuth), so a reload can never get stuck on the loading screen.
 */
let bootstrapPromise: Promise<void> | null = null;

export function bootstrapSession(dispatch: AppDispatch): Promise<void> {
  if (bootstrapPromise) return bootstrapPromise;

  bootstrapPromise = (async () => {
    try {
      // Raw axios under the hood: never intercepted, never recursive.
      const accessToken = await refreshAccessToken();
      if (!accessToken) {
        dispatch(clearAuth());
        return;
      }

      try {
        // /auth/me returns the profile + the full permissions array.
        const profile = await getMeApi();
        dispatch(setUser(profile));
        dispatch(setBootstrapped(true));
      } catch {
        // Deactivated, pending, or revoked user rejected by /auth/me/.
        dispatch(clearAuth());
      }
    } catch {
      // No refresh cookie, invalid/expired session, or backend unavailable.
      dispatch(clearAuth());
    } finally {
      bootstrapPromise = null;
    }
  })();

  return bootstrapPromise;
}

/** Test-only helper: forget the in-flight bootstrap between tests. */
export function __resetSessionBootstrap(): void {
  bootstrapPromise = null;
}
