"use client";

import React, { Suspense } from "react";
import { useParams } from "next/navigation";
import { AuthGate } from "@/components/auth/AuthGate";
import { AudienceDetailView } from "@/features/audience/components/audience-detail-view";

function AudienceDetailContent() {
  const params = useParams<{ id?: string | string[] }>();
  const rawId = params?.id;
  const audienceId = Array.isArray(rawId) ? rawId[0] : rawId ?? "";

  return <AudienceDetailView audienceId={audienceId} />;
}

function DetailFallback() {
  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-[#F4F3FB]">
      <div className="h-72 w-full max-w-5xl animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
    </div>
  );
}

export default function AudienceDetailPage() {
  return (
    <Suspense fallback={<DetailFallback />}>
      <AuthGate permission="audience.view">
        <AudienceDetailContent />
      </AuthGate>
    </Suspense>
  );
}
