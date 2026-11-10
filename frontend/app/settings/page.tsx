"use client";

import React from "react";
import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { SettingsIcon } from "@/components/icons";

export default function SettingsPage() {
  return (
    <AuthGate permission="org.manage">
      <AppShell title="Settings" breadcrumb="Administration / Settings">
        <div className="space-y-6 pb-12">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              Settings
            </h1>
            <p className="text-sm text-[#5B607A] mt-1">
              Configure workspace settings, branding, and organisation preferences.
            </p>
          </div>

          {/* Placeholder content */}
          <div className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs flex flex-col items-center justify-center py-20 gap-4">
            <div className="h-14 w-14 rounded-2xl bg-[#F4F0FD] flex items-center justify-center">
              <SettingsIcon size={28} className="text-[#6D4FD3]" />
            </div>
            <div className="text-center max-w-xs">
              <p className="text-sm font-semibold text-[#0F1222]">
                Settings coming soon
              </p>
              <p className="text-xs text-[#5B607A] mt-1">
                Organisation configuration, notification preferences, and workspace settings will be available here.
              </p>
            </div>
          </div>
        </div>
      </AppShell>
    </AuthGate>
  );
}

