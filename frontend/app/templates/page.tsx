"use client";

import React from "react";
import { AppShell } from "@/components/layout/app-shell";
import { AuthGate } from "@/components/auth/AuthGate";
import { TemplatesIcon } from "@/components/icons";

export default function TemplatesPage() {
  return (
    <AuthGate permission="templates.view">
      <AppShell title="Templates" breadcrumb="Workspace / Templates">
        <div className="space-y-6 pb-12">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              Templates
            </h1>
            <p className="text-sm text-[#5B607A] mt-1">
              Design and manage localized message templates across 13 Indian languages.
            </p>
          </div>

          {/* Placeholder content */}
          <div className="bg-white rounded-2xl border border-[#E3E1F1] shadow-xs flex flex-col items-center justify-center py-20 gap-4">
            <div className="h-14 w-14 rounded-2xl bg-[#F4F0FD] flex items-center justify-center">
              <TemplatesIcon size={28} className="text-[#6D4FD3]" />
            </div>
            <div className="text-center max-w-xs">
              <p className="text-sm font-semibold text-[#0F1222]">
                Templates module coming soon
              </p>
              <p className="text-xs text-[#5B607A] mt-1">
                Multilingual template authoring with dynamic variable substitution will be available here.
              </p>
            </div>
          </div>
        </div>
      </AppShell>
    </AuthGate>
  );
}

