"use client";

import React from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { clearAuth } from "@/features/auth/authSlice";
import { logoutApi } from "@/api/auth";

export default function ForbiddenPage() {
  const router = useRouter();
  const dispatch = useAppDispatch();
  const user = useAppSelector((state) => state.auth.user);

  const handleLogout = async () => {
    try {
      await logoutApi();
    } catch {
      // Ignore network errors
    } finally {
      dispatch(clearAuth());
      router.push("/login");
    }
  };

  const roleLabel =
    user?.role === "ADMIN"
      ? "Administrator"
      : user?.role === "CAMPAIGN_MANAGER"
      ? "Campaign Manager"
      : user?.role === "COMMUNICATION_TEAM"
      ? "Communication Team"
      : "Standard User";

  return (
    <div className="min-h-screen w-full flex flex-col justify-between bg-[#F4F3FB] text-[#0F1222] p-4 sm:p-8">
      {/* Top Header */}
      <header className="w-full max-w-5xl mx-auto flex items-center justify-between py-2">
        <Link href="/dashboard" className="flex items-center gap-3 group">
          <div className="relative h-9 w-9 rounded-xl overflow-hidden shrink-0 flex items-center justify-center bg-white shadow-xs border border-[#E3E1F1]">
            <Image
              src="/logo.png"
              alt="SANDESH Logo"
              width={36}
              height={36}
              priority
              className="object-contain"
            />
          </div>
          <span className="font-extrabold text-xl tracking-tight text-[#2B366D] group-hover:text-[#6D4FD3] transition-colors">
            SANDESH
          </span>
        </Link>
        {user && (
          <span className="text-xs font-medium text-[#5B607A] bg-white px-3 py-1.5 rounded-full border border-[#E3E1F1]">
            Signed in as <strong className="text-[#0F1222]">{user.full_name}</strong>
          </span>
        )}
      </header>

      {/* Main 403 Card */}
      <main className="flex-1 flex items-center justify-center py-10">
        <div className="w-full max-w-md bg-white rounded-2xl border border-[#E3E1F1] shadow-xs p-6 sm:p-8 text-center space-y-6 animate-in fade-in zoom-in-95 duration-200">
          {/* Lock / Restriction Icon */}
          <div className="h-14 w-14 rounded-2xl bg-[#F4F0FD] text-[#6D4FD3] border border-[#E9E2FB] flex items-center justify-center mx-auto shadow-2xs">
            <svg
              className="w-7 h-7"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
              />
            </svg>
          </div>

          {/* Microcopy required by PRD Section 6.5 */}
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-rose-50 border border-rose-200 text-rose-700 text-[11px] font-semibold uppercase tracking-wider mb-1">
              HTTP 403 Forbidden
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              Access restricted
            </h1>
            <p className="text-sm text-[#5B607A] leading-relaxed">
              You don&apos;t have permission to access this page. If you believe you need access, contact your administrator.
            </p>
          </div>

          {/* Current Role Chip */}
          {user && (
            <div className="p-3 rounded-xl bg-[#FAF9FD] border border-[#E9E2FB] text-xs text-[#5B607A] flex items-center justify-between">
              <span>Your assigned role:</span>
              <span className="font-semibold text-[#6D4FD3] bg-white px-2 py-0.5 rounded-md border border-[#E3E1F1]">
                {roleLabel}
              </span>
            </div>
          )}

          {/* Actions */}
          <div className="space-y-3 pt-2">
            <Link
              href="/dashboard"
              className="w-full inline-flex items-center justify-center px-4 py-2.5 rounded-xl bg-[#6D4FD3] hover:bg-[#5B3FBD] text-white text-sm font-semibold transition-all duration-150 shadow-xs active:scale-95 cursor-pointer"
            >
              Back to dashboard
            </Link>

            {user && (
              <button
                type="button"
                onClick={handleLogout}
                className="w-full inline-flex items-center justify-center px-4 py-2 rounded-xl text-xs font-semibold text-[#5B607A] hover:text-rose-600 hover:bg-rose-50 transition-colors cursor-pointer"
              >
                Sign in with another account
              </button>
            )}
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="text-center text-xs text-[#5B607A] py-2">
        SANDESH Communication Platform &bull; Role-Based Access Control
      </footer>
    </div>
  );
}

