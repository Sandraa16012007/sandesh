"use client";

import React, { useEffect, useState } from "react";

interface MSWProviderProps {
  children: React.ReactNode;
}

const enableMsw = process.env.NEXT_PUBLIC_ENABLE_MSW === "true";

export function MSWProvider({ children }: MSWProviderProps) {
  const [isReady, setIsReady] = useState(() => !enableMsw);

  useEffect(() => {
    if (enableMsw && typeof window !== "undefined") {
      import("@/lib/msw/browser")
        .then(({ worker }) => {
          if (worker) {
            return worker.start();
          }
        })
        .then(() => setIsReady(true))
        .catch((err) => {
          console.error("Failed to start Mock Service Worker:", err);
          setIsReady(true);
        });
    } else if (!enableMsw && typeof window !== "undefined" && "serviceWorker" in navigator) {
      navigator.serviceWorker.getRegistrations().then((registrations) => {
        for (const registration of registrations) {
          registration.unregister();
        }
      });
    }
  }, []);

  if (!isReady) {
    return null;
  }

  return <>{children}</>;
}
