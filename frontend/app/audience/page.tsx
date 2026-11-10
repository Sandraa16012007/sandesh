"use client";

import React from "react";
import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { AudienceIcon } from "@/components/icons";
import { useIsReadOnly } from "@/hooks";

export default function AudiencePage() {
  const isReadOnly = useIsReadOnly("audience");

  return (
    <AuthGate permission="audience.view">
      <AppShell title="Audience" breadcrumb="Workspace / Audience">
        <div className="space-y-6 pb-12">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
                  Audience
                </h1>
                {isReadOnly && (
                  <span className="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-amber-50 text-amber-600 border border-amber-200">
                    Read-only
                  </span>
                )}
              </div>
              <p className="text-sm text-[#5B607A] mt-1">
                {isReadOnly
                  ? "You have read-only access to audience data."
                  : "Manage your contact database and recipient lists."}
              </p>
            </div>
          </div>

          {/* Placeholder content */}
          <div className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs flex flex-col items-center justify-center py-20 gap-4">
            <div className="h-14 w-14 rounded-2xl bg-[#F4F0FD] flex items-center justify-center">
              <AudienceIcon size={28} className="text-[#6D4FD3]" />
            </div>
            <div className="text-center max-w-xs">
              <p className="text-sm font-semibold text-[#0F1222]">
                Audience module coming soon
              </p>
              <p className="text-xs text-[#5B607A] mt-1">
                Contact management and audience segmentation will be available here.
              </p>
            </div>
          </div>
        </div>
      </AppShell>
    </AuthGate>
  );
}

