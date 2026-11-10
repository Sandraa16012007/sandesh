"use client";

import React, { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { AuthGate } from "@/components/auth/AuthGate";
import { AppShell } from "@/components/layout/app-shell";
import { UserManagementView } from "@/features/users/components/user-management-view";
import { USER_STATUS_VALUES } from "@/features/users/constants";
import type { UserStatus } from "@/types/users";

function UsersPageContent() {
  const searchParams = useSearchParams();
  const statusParam = searchParams?.get("status") ?? "";

  const initialStatus: UserStatus | "" = USER_STATUS_VALUES.includes(
    statusParam as UserStatus
  )
    ? (statusParam as UserStatus)
    : "";

  return <UserManagementView initialStatus={initialStatus} />;
}

function UsersPageFallback() {
  return (
    <AppShell title="User Management" breadcrumb="Administration / Users">
      <div className="space-y-6 pb-12">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
            User Management
          </h1>
          <p className="mt-1 text-sm text-[#5B607A]">
            Manage workspace access, review registration requests and control
            user roles.
          </p>
        </div>
        <div className="h-64 animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
      </div>
    </AppShell>
  );
}

export default function UsersPage() {
  return (
    <AuthGate permission="users.manage">
      <Suspense fallback={<UsersPageFallback />}>
        <UsersPageContent />
      </Suspense>
    </AuthGate>
  );
}
