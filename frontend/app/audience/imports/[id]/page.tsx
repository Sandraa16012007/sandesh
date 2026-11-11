"use client";

import React, { Suspense } from "react";
import { useParams } from "next/navigation";
import { AuthGate } from "@/components/auth/AuthGate";
import { ImportJobDetailView } from "@/features/audience/components/import-job-detail-view";

function ImportJobDetailContent() {
  const params = useParams<{ id?: string | string[] }>();
  const rawId = params?.id;
  const jobId = Array.isArray(rawId) ? rawId[0] : rawId ?? "";

  return <ImportJobDetailView jobId={jobId} />;
}

function DetailFallback() {
  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-[#F4F3FB]">
      <div className="h-72 w-full max-w-5xl animate-pulse rounded-2xl border border-[#E3E1F1] bg-white" />
    </div>
  );
}

export default function AudienceImportJobPage() {
  return (
    <Suspense fallback={<DetailFallback />}>
      <AuthGate permission="audience.view">
        <ImportJobDetailContent />
      </AuthGate>
    </Suspense>
  );
}
