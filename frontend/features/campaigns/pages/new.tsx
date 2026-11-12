"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";

import { AuthGate } from "@/components/auth/AuthGate";
import { AppShell } from "@/components/layout/app-shell";
import { createCampaignApi } from "@/api/campaigns";
import { parseApiError } from "@/lib/api-error";
import {
  CampaignForm,
  type CampaignFormValues,
} from "@/features/campaigns/components/campaign-form";

export default function CampaignNewPage() {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (values: CampaignFormValues) => {
    setServerError(null);
    setIsSubmitting(true);
    try {
      const campaign = await createCampaignApi(values);
      router.push(`/campaigns/${campaign.id}`);
      router.refresh();
    } catch (error) {
      setServerError(parseApiError(error).message);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthGate permission="campaigns.create">
      <AppShell title="New campaign" breadcrumb="Workspace / Campaigns / New">
        <div className="mx-auto max-w-4xl space-y-6 pb-12">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              New campaign
            </h1>
            <p className="mt-1 text-sm text-[#5B607A]">
              Campaigns are created as drafts. Submit for approval once the
              audience and schedule are ready.
            </p>
          </div>

          <CampaignForm
            submitLabel="Create draft"
            isSubmitting={isSubmitting}
            serverError={serverError}
            onSubmit={handleSubmit}
            onCancel={() => router.push("/campaigns")}
          />
        </div>
      </AppShell>
    </AuthGate>
  );
}
