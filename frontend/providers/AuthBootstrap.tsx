"use client";

import React, { useEffect } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { clearAuth, setUser } from "@/features/auth/authSlice";
import { getMeApi } from "@/api/auth";
import { bootstrapSession } from "@/features/auth/session-bootstrap";

/**
 * Restores the session on first load (and after a full page reload).
 *
 * The actual work lives in a module-level singleton (`bootstrapSession`) so
 * that React StrictMode's double effect invocation, route transitions and the
 * axios 401 interceptor all share a single refresh request. This component
 * never cancels an in-flight bootstrap on unmount — a StrictMode cleanup must
 * not be able to strand the app on the loading screen.
 */
export function AuthBootstrap({ children }: { children: React.ReactNode }) {
  const dispatch = useAppDispatch();
  const isBootstrapped = useAppSelector((state) => state.auth.isBootstrapped);
  const isAuthenticated = useAppSelector((state) => state.auth.isAuthenticated);
  const user = useAppSelector((state) => state.auth.user);

  useEffect(() => {
    if (!isBootstrapped) {
      void bootstrapSession(dispatch);
      return;
    }

    // Authenticated without a profile (e.g. only a token was restored):
    // hydrate the profile exactly once.
    if (isAuthenticated && !user) {
      let cancelled = false;

      getMeApi()
        .then((profile) => {
          if (!cancelled) dispatch(setUser(profile));
        })
        .catch(() => {
          if (!cancelled) dispatch(clearAuth());
        });

      return () => {
        cancelled = true;
      };
    }
  }, [dispatch, isBootstrapped, isAuthenticated, user]);

  return <>{children}</>;
}
