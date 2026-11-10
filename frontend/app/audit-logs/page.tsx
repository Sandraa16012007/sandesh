"use client";

import React from "react";
import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { AuditLogsIcon } from "@/components/icons";

export default function AuditLogsPage() {
  return (
    <AuthGate permission="audit.view">
      <AppShell title="Audit Log" breadcrumb="Administration / Audit Log">
        <div className="space-y-6 pb-12">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              Audit Log
            </h1>
            <p className="text-sm text-[#5B607A] mt-1">
              Track all administrative actions and system events across the workspace.
            </p>
          </div>

          {/* Placeholder content */}
          <div className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs flex flex-col items-center justify-center py-20 gap-4">
            <div className="h-14 w-14 rounded-2xl bg-[#F4F0FD] flex items-center justify-center">
              <AuditLogsIcon size={28} className="text-[#6D4FD3]" />
            </div>
            <div className="text-center max-w-xs">
              <p className="text-sm font-semibold text-[#0F1222]">
                Audit log coming soon
              </p>
              <p className="text-xs text-[#5B607A] mt-1">
                Detailed event logs, action attribution, and compliance reporting will be available here.
              </p>
            </div>
          </div>
        </div>
      </AppShell>
    </AuthGate>
  );
}

