"use client";

import React, { useEffect } from "react";
import Image from "next/image";
import { useRouter, usePathname } from "next/navigation";
import { useAppSelector } from "@/lib/store";

interface AuthGateProps {
  children: React.ReactNode;
}

export function AuthGate({ children }: AuthGateProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { isAuthenticated, isBootstrapped } = useAppSelector(
    (state) => state.auth
  );

  useEffect(() => {
    if (isBootstrapped && !isAuthenticated) {
      const returnUrl = encodeURIComponent(pathname || "/dashboard");
      router.replace(`/login?next=${returnUrl}`);
    }
  }, [isAuthenticated, isBootstrapped, pathname, router]);

  if (!isBootstrapped) {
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
              Verifying workspace session...
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return <>{children}</>;
}

