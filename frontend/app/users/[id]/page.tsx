"use client";

import React, { Suspense } from "react";
import Image from "next/image";
import { useParams } from "next/navigation";
import { AuthGate } from "@/components/auth/AuthGate";
import { UserDetailView } from "@/features/users/components/user-detail-view";

function UserDetailContent() {
  const params = useParams<{ id?: string | string[] }>();
  const rawId = params?.id;
  const userId = Array.isArray(rawId) ? rawId[0] : rawId ?? "";

  return <UserDetailView userId={userId} />;
}

/**
 * Fallback for the dynamic route. Deliberately avoids navigation hooks
 * (`usePathname`) because the route id is only available at runtime.
 */
function UserDetailFallback() {
  return (
    <div className="flex min-h-screen w-full flex-col items-center justify-center bg-[#F4F3FB]">
      <div className="flex flex-col items-center gap-4">
        <div className="relative flex h-12 w-12 items-center justify-center overflow-hidden rounded-2xl border border-[#E3E1F1] bg-white p-2 shadow-xs">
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
          <span className="text-xl font-extrabold tracking-tight text-[#2B366D]">
            SANDESH
          </span>
          <p className="mt-1 text-xs font-medium text-[#5B607A]">
            Loading user details…
          </p>
        </div>
      </div>
    </div>
  );
}

export default function UserDetailPage() {
  return (
    <Suspense fallback={<UserDetailFallback />}>
      <AuthGate permission="users.manage">
        <UserDetailContent />
      </AuthGate>
    </Suspense>
  );
}
