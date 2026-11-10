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
}

export function AuthGate({ children, permission }: AuthGateProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { isAuthenticated, isBootstrapped, user } = useAppSelector(
    (state) => state.auth
  );

  const requiredPermission =
    permission || (pathname ? getRequiredPermissionForPath(pathname) : null);

  const hasAccess =
    !requiredPermission || (user ? hasPermission(user, requiredPermission) : false);

  useEffect(() => {
    if (!isBootstrapped) return;

    if (!isAuthenticated) {
      const returnUrl = encodeURIComponent(pathname || "/dashboard");
      router.replace(`/login?next=${returnUrl}`);
      return;
    }

    // Authenticated user lacks required permission for this page/route
    if (user && requiredPermission && !hasAccess) {
      router.replace("/403");
    }
  }, [
    isAuthenticated,
    isBootstrapped,
    user,
    requiredPermission,
    hasAccess,
    pathname,
    router,
  ]);

  // Loading state: do not reveal any protected content
  if (!isBootstrapped || (isAuthenticated && !user)) {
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
              Verifying workspace session & permissions...
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  // Deny access if permission is missing
  if (requiredPermission && !hasAccess) {
    return null;
  }

  return <>{children}</>;
}

export default AuthGate;
