"use client";

import React from "react";
import Link from "next/link";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/button";

export default function PendingApprovalPage() {
  return (
    <AuthLayout>
      <div className="space-y-6 text-center py-4">
        {/* Status Icon Banner */}
        <div className="mx-auto w-16 h-16 rounded-2xl bg-amber-50 border border-amber-200 text-amber-600 flex items-center justify-center text-3xl shadow-xs">
          ⏳
        </div>

        {/* Content */}
        <div className="space-y-2">
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F1222]">
            Your request is under review
          </h2>
          <p className="text-xs sm:text-sm text-[#5B607A] max-w-sm mx-auto leading-relaxed">
            Your registration was successful. An administrator must approve your
            account before you can access SANDESH.
          </p>
        </div>

        {/* Informational checklist */}
        <div className="p-4 rounded-xl bg-[#FAF9FD] border border-[#E3E1F1] text-start space-y-2.5 text-xs text-[#5B607A]">
          <div className="flex items-center gap-2">
            <span className="text-emerald-600 font-bold">✓</span>
            <span>Registration details saved securely</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-amber-600 font-bold">•</span>
            <span>Admin notification queued for review</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[#9EA2B8]">•</span>
            <span>You will be granted workspace access upon approval</span>
          </div>
        </div>

        {/* Action Button */}
        <div className="pt-2">
          <Link href="/login" className="block w-full">
            <Button
              type="button"
              variant="outline"
              size="lg"
              className="w-full text-sm font-semibold py-2.5 rounded-xl"
            >
              Back to sign in
            </Button>
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}

