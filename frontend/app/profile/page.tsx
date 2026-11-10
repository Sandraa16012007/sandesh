"use client";

import React from "react";
import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { useAppSelector } from "@/lib/store";
import { ProfileIcon } from "@/components/icons";

export default function ProfilePage() {
  const user = useAppSelector((state) => state.auth.user);

  const roleLabel: Record<string, string> = {
    ADMIN: "Administrator",
    CAMPAIGN_MANAGER: "Campaign Manager",
    COMMUNICATION_TEAM: "Communication Team",
  };

  const fields = [
    { label: "Full Name", value: user?.full_name },
    { label: "Email", value: user?.email },
    { label: "Role", value: user?.role ? (roleLabel[user.role] ?? user.role) : undefined },
    { label: "Designation", value: user?.designation },
    { label: "Department", value: user?.department?.name },
    { label: "Phone", value: user?.phone },
  ];

  return (
    <AuthGate>
      <AppShell title="Profile" breadcrumb="Account / Profile">
        <div className="max-w-2xl space-y-6 pb-12">
          {/* Header */}
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              Your Profile
            </h1>
            <p className="text-sm text-[#5B607A] mt-1">
              Your account information and workspace role.
            </p>
          </div>

          {/* Profile Card */}
          <div className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs overflow-hidden">
            {/* Avatar header */}
            <div className="px-6 pt-6 pb-5 flex items-center gap-4 border-b border-[#E3E1F1]/70">
              <div className="h-14 w-14 rounded-full bg-[#F4F0FD] text-[#6D4FD3] border-2 border-[#E9E2FB] font-bold text-xl flex items-center justify-center shrink-0">
                {user?.full_name
                  ?.split(" ")
                  .map((n) => n[0])
                  .slice(0, 2)
                  .join("")
                  .toUpperCase() || "?"}
              </div>
              <div>
                <p className="text-base font-semibold text-[#0F1222]">
                  {user?.full_name || "—"}
                </p>
                <div className="flex items-center gap-2 mt-0.5">
                  {user?.role && (
                    <span className="inline-flex items-center px-2 py-0.5 text-[10px] font-semibold rounded-full bg-[#EBE8F7] text-[#6D4FD3]">
                      {roleLabel[user.role] ?? user.role}
                    </span>
                  )}
                  <span
                    className={`inline-flex items-center px-2 py-0.5 text-[10px] font-semibold rounded-full ${
                      user?.status === "ACTIVE"
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-amber-50 text-amber-700"
                    }`}
                  >
                    {user?.status ?? "—"}
                  </span>
                </div>
              </div>
            </div>

            {/* Detail rows */}
            <div className="divide-y divide-[#E3E1F1]/60">
              {fields.map(({ label, value }) => (
                <div
                  key={label}
                  className="flex items-start gap-4 px-6 py-3.5"
                >
                  <span className="text-xs font-medium text-[#5B607A] w-28 shrink-0 pt-0.5">
                    {label}
                  </span>
                  <span className="text-sm text-[#0F1222] flex-1">
                    {value || <span className="text-[#9EA2B8]">—</span>}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Permissions summary */}
          {user?.permissions && user.permissions.length > 0 && (
            <div className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs p-6">
              <div className="flex items-center gap-2 mb-4">
                <ProfileIcon size={18} className="text-[#6D4FD3]" />
                <h2 className="text-sm font-semibold text-[#0F1222]">
                  Your Permissions
                </h2>
                <span className="ml-auto text-[11px] text-[#5B607A]">
                  {user.permissions.length} granted
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {user.permissions.map((perm) => (
                  <span
                    key={perm}
                    className="px-2 py-0.5 text-[11px] font-mono font-medium rounded-lg bg-[#F4F3FB] text-[#5B607A] border border-[#E3E1F1]"
                  >
                    {perm}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </AppShell>
    </AuthGate>
  );
}

