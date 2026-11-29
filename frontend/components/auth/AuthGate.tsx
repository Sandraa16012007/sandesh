"use client";

import React, { useEffect } from "react";
import Image from "next/image";
import { useRouter, usePathname } from "next/navigation";
import { useAppSelector } from "@/lib/store";
import {
  hasPermission,
  getRequiredPermissionForPath,
  PermissionCode,
} from "@/lib/permissions";

interface AuthGateProps {
  children: React.ReactNode;
  permission?: PermissionCode | string | string[];
  returnTo?: string;
}

/**
 * Loader shown while the auth session is still being initialized (bootstrap
 * in flight). No protected content is rendered during this state.
 */
function AuthLoading() {
  return (
    <div className="min-h-screen w-full flex flex-col items-center justify-center bg-[#F4F3FB] text-[#0F1222]">
      <div className="flex flex-col items-center gap-4 animate-pulse">
        <div className="relative h-12 w-12 rounded-2xl overflow-hidden shadow-xs bg-white p-2 flex items-center justify-center border border-[#E3E1F1]">
          <Image
            src="/logo.png"
            alt="SANDESH Logo"
            width={40}
            height={40}
            className="object-contain"
            priority
          />
        </div>
        <div className="flex flex-col items-center">
          <span className="font-extrabold text-xl tracking-tight text-[#2B366D]">
            SANDESH
          </span>
          <p className="text-xs text-[#5B607A] mt-1 font-medium">
            Verifying workspace session &amp; permissions...
          </p>
        </div>
      </div>
    </div>
  );
}

export function AuthGate({ children, permission, returnTo }: AuthGateProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { status, isAuthenticated, user } = useAppSelector((state) => state.auth);

  const requiredPermission =
    permission || (pathname ? getRequiredPermissionForPath(pathname) : null);

  const hasAccess =
    !requiredPermission || (user ? hasPermission(user, requiredPermission) : false);

  // --- Terminal-state redirects (run once initialization has finished) ---
  useEffect(() => {
    if (status !== "unauthenticated") return;

    const returnUrl = encodeURIComponent(returnTo || pathname || "/dashboard");
    router.replace(`/login?next=${returnUrl}`);
  }, [status, pathname, router, returnTo]);

  useEffect(() => {
    // Wait until the profile (and therefore permissions) is hydrated. During
    // bootstrap the access token lands before /auth/me returns, so checking
    // permissions now would wrongly bounce an authorized user to /403.
    if (status !== "authenticated" || !user) return;
    if (!requiredPermission || hasAccess) return;

    router.replace("/403");
  }, [status, user, requiredPermission, hasAccess, router]);

  // 1. Initializing: do not reveal any protected content, not even a shell.
  if (status === "initializing") {
    return <AuthLoading />;
  }

  // 2. Unauthenticated after initialization: send to login.
  if (status === "unauthenticated") {
    return null;
  }

  // 3. Authenticated but the profile is still being fetched (refresh → /auth/me).
  if (isAuthenticated && !user) {
    return <AuthLoading />;
  }

  // 4. Authenticated but missing the required permission for this route.
  if (requiredPermission && !hasAccess) {
    return null;
  }

  return <>{children}</>;
}

export default AuthGate;
