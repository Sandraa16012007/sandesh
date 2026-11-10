"use client";

import React, { useEffect } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setAccessToken, clearAuth } from "@/features/auth/authSlice";
import { refreshApi } from "@/api/auth";

export function AuthBootstrap({ children }: { children: React.ReactNode }) {
  const dispatch = useAppDispatch();
  const isBootstrapped = useAppSelector((state) => state.auth.isBootstrapped);

  useEffect(() => {
    if (!isBootstrapped) {
      refreshApi()
        .then((res) => {
          if (res.access) {
            dispatch(setAccessToken(res.access));
          } else {
            dispatch(clearAuth());
          }
        })
        .catch(() => {
          // No active session or cookie not present
          dispatch(clearAuth());
        });
    }
  }, [dispatch, isBootstrapped]);

  return <>{children}</>;
}

