"use client";

import React, { useEffect, useRef } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import {
  setAccessToken,
  setUser,
  clearAuth,
  setBootstrapped,
} from "@/features/auth/authSlice";
import { refreshApi, getMeApi } from "@/api/auth";

export function AuthBootstrap({ children }: { children: React.ReactNode }) {
  const dispatch = useAppDispatch();
  const isBootstrapped = useAppSelector((state) => state.auth.isBootstrapped);
  const isAuthenticated = useAppSelector((state) => state.auth.isAuthenticated);
  const user = useAppSelector((state) => state.auth.user);
  const isFetchingRef = useRef(false);

  useEffect(() => {
    let isMounted = true;

    async function bootstrapSession() {
      if (isFetchingRef.current) return;
      isFetchingRef.current = true;

      try {
        const refreshRes = await refreshApi();
        if (refreshRes.access && isMounted) {
          dispatch(setAccessToken(refreshRes.access));
          try {
            // Fetch profile and complete permissions array from /api/v1/auth/me/
            const profile = await getMeApi();
            if (isMounted) {
              dispatch(setUser(profile));
              dispatch(setBootstrapped(true));
            }
          } catch {
            // Deactivated, pending, or revoked user rejected by /auth/me/
            if (isMounted) {
              dispatch(clearAuth());
            }
          }
        } else if (isMounted) {
          dispatch(clearAuth());
        }
      } catch {
        // No refresh cookie or invalid session
        if (isMounted) {
          dispatch(clearAuth());
        }
      } finally {
        isFetchingRef.current = false;
      }
    }

    if (!isBootstrapped) {
      bootstrapSession();
    } else if (isAuthenticated && !user && !isFetchingRef.current) {
      isFetchingRef.current = true;
      getMeApi()
        .then((profile) => {
          if (isMounted) {
            dispatch(setUser(profile));
          }
        })
        .catch(() => {
          if (isMounted) {
            dispatch(clearAuth());
          }
        })
        .finally(() => {
          isFetchingRef.current = false;
        });
    }

    return () => {
      isMounted = false;
    };
  }, [dispatch, isBootstrapped, isAuthenticated, user]);

  return <>{children}</>;
}
