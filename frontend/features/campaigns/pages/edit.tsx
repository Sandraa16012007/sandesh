"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { AuthGate } from "@/components/auth/AuthGate";
import { AppShell } from "@/components/layout/app-shell";
import { LoaderIcon } from "@/components/icons";
import { updateCampaignApi } from "@/api/campaigns";
import { parseApiError } from "@/lib/api-error";
import { useCampaign } from "@/features/campaigns/hooks";
import {
  CampaignForm,
  toLocalInput,
  type CampaignFormValues,
} from "@/features/campaigns/components/campaign-form";
import { InlineAlert } from "@/features/users/components/inline-alert";

export default function CampaignEditPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params?.id ? Number(params.id) : null;
  const { campaign, isLoading, error, refresh } = useCampaign(id);
  const [serverError, setServerError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (values: CampaignFormValues) => {
    if (!id) return;
    setServerError(null);
    setIsSubmitting(true);
    try {
      await updateCampaignApi(id, values);
      refresh();
      router.push(`/campaigns/${id}`);
      router.refresh();
    } catch (err) {
      setServerError(parseApiError(err).message);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthGate permission="campaigns.create">
      <AppShell
        title={campaign ? `Edit ${campaign.code}` : "Edit campaign"}
        breadcrumb="Workspace / Campaigns / Edit"
      >
        <div className="mx-auto max-w-4xl space-y-6 pb-12">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222]">
              {campaign ? `Edit ${campaign.code}` : "Edit campaign"}
            </h1>
            <p className="mt-1 text-sm text-[#5B607A]">
              Only draft campaigns can be edited. Submitting or approving a
              campaign locks its details.
            </p>
          </div>

          {isLoading ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-[#E3E1F1] bg-white py-16">
              <LoaderIcon size={24} className="animate-spin text-[#6D4FD3]" />
              <p className="mt-2 text-xs text-[#5B607A]">Loading campaign…</p>
            </div>
          ) : error ? (
            <InlineAlert tone="error" title="Could not load campaign">
              {error.message}
            </InlineAlert>
          ) : !campaign ? (
            <InlineAlert tone="error" title="Campaign not found">
              The campaign may have been removed or you no longer have access.
            </InlineAlert>
          ) : campaign.status !== "DRAFT" ? (
            <div className="space-y-4 rounded-lg border border-[#E3E1F1] bg-white p-6">
              <InlineAlert tone="info" title="This campaign is locked">
                {campaign.code} is in {campaign.status_display} status and cannot
                be edited. Revert it to draft first if changes are required.
              </InlineAlert>
              <Link
                href={`/campaigns/${campaign.id}`}
                className="inline-flex items-center justify-center rounded-md border border-[#E3E1F1] bg-white px-4 py-2.5 text-sm font-semibold text-[#0F1222] transition-colors hover:bg-[#F4F3FB]"
              >
                Back to campaign
              </Link>
            </div>
          ) : (
            <CampaignForm
              key={campaign.id}
              submitLabel="Save changes"
              isSubmitting={isSubmitting}
              serverError={serverError}
              defaultValues={{
                title: campaign.title,
                description: campaign.description ?? "",
                category: campaign.category,
                objectives: campaign.objectives ?? "",
                segment: campaign.segment ? String(campaign.segment) : "",
                start_at: toLocalInput(campaign.start_at),
                end_at: toLocalInput(campaign.end_at),
              }}
              onSubmit={handleSubmit}
              onCancel={() => router.push(`/campaigns/${campaign.id}`)}
            />
          )}
        </div>
      </AppShell>
    </AuthGate>
  );
}
