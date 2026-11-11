"use client";

import React, { Suspense } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AuthGate } from "@/components/auth/AuthGate";
import { Button } from "@/components/ui/button";
import { ChevronRightIcon } from "@/components/icons";
import { AudienceForm } from "@/features/audience/components/audience-form";
import { useAudienceDetail } from "@/features/audience/hooks/useAudience";
import { ErrorState } from "@/features/users/components/table-states";

function EditAudienceContent() {
  const params = useParams<{ id?: string | string[] }>();
  const rawId = params?.id;
  const audienceId = Array.isArray(rawId) ? rawId[0] : rawId ?? "";
  const { member, isLoading, error, refresh } = useAudienceDetail(audienceId);

  if (isLoading && !member) {
    return (
      <div className="flex min-h-screen w-full items-center justify-center bg-[#F4F3FB]">
        <div className="h-72 w-full max-w-5xl animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
      </div>
    );
  }

  if (error && !member) {
    return (
      <div className="min-h-screen bg-[#F4F3FB] p-6">
        <div className="mx-auto max-w-5xl space-y-4">
          <Link
            href="/audience"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#5B607A] transition-colors hover:text-[#6D4FD3]"
          >
            <ChevronRightIcon size={14} className="rotate-180" />
            Back to audience
          </Link>
          <div className="rounded-2xl border border-[#E3E1F1] bg-white shadow-xs">
            <ErrorState
              title={
                error.status === 404
                  ? "Audience member not found"
                  : "Audience member could not be loaded"
              }
              message={error.message}
              onRetry={refresh}
            />
          </div>
          <Button type="button" variant="outline" onClick={() => refresh()}>
            Try again
          </Button>
        </div>
      </div>
    );
  }

  return member ? <AudienceForm mode="edit" member={member} /> : null;
}

function EditFallback() {
  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-[#F4F3FB]">
      <div className="h-72 w-full max-w-5xl animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
    </div>
  );
}

export default function EditAudiencePage() {
  return (
    <Suspense fallback={<EditFallback />}>
      <AuthGate permission="audience.write">
        <EditAudienceContent />
      </AuthGate>
    </Suspense>
  );
}
