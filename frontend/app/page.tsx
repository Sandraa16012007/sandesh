"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAppSelector } from "@/lib/store";

/**
 * Root route. The store boots the session via AuthBootstrap in the root
 * layout, so this page only redirects once initialization finishes:
 *   - authenticated  → /dashboard
 *   - unauthenticated → /login
 * Nothing protected is rendered before the session state is known.
 */
export default function Home() {
  const { status } = useAppSelector((state) => state.auth);
  const router = useRouter();

  useEffect(() => {
    if (status === "initializing") return;

    router.replace(status === "authenticated" ? "/dashboard" : "/login");
  }, [status, router]);

  return null;
}
