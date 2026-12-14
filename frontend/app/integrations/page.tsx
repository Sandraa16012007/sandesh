"use client";

import React, { useMemo, useState } from "react";
import { AuthGate } from "@/components/auth";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { CampaignIntegrationsTab } from "@/features/campaigns/components/campaign-integrations-tab";
import { DistributionPanel, controlClass, labelClass } from "@/features/campaigns/components/distribution-display";
import { useCampaigns } from "@/features/campaigns/hooks";
import { InlineAlert } from "@/features/users/components/inline-alert";

function CampaignProviderSelection() {
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<number | null>(null);
  const params = useMemo(() => ({ page }), [page]);
  const { campaigns, isLoading, error, previous, next } = useCampaigns(params);
  const id = selected ?? campaigns[0]?.id;
  return <div className="space-y-5 pb-10">
    <DistributionPanel title="Campaign context">
      {error && <InlineAlert tone="error" title="Could not load campaigns">{error.message}</InlineAlert>}
      {isLoading && <p role="status" className="text-sm text-[#5B607A]">Loading campaigns…</p>}
      {!isLoading && !error && campaigns.length === 0 && <p className="text-sm text-[#5B607A]">Create a campaign to inspect its delivery providers.</p>}
      {!!campaigns.length && <div className="flex flex-wrap items-end gap-2">
        <label className={`${labelClass} min-w-56 grow`}><span>Campaign</span><select className={controlClass} value={id} onChange={event => setSelected(Number(event.target.value))}>
          {campaigns.map(campaign => <option key={campaign.id} value={campaign.id}>{campaign.code} · {campaign.title}</option>)}
        </select></label>
        {(previous || next) && <>
          <Button type="button" size="sm" variant="outline" disabled={!previous} onClick={() => { setSelected(null); setPage(p => p - 1); }}>Previous campaigns</Button>
          <Button type="button" size="sm" variant="outline" disabled={!next} onClick={() => { setSelected(null); setPage(p => p + 1); }}>More campaigns</Button>
        </>}
      </div>}
    </DistributionPanel>
    {id && <CampaignIntegrationsTab key={id} campaignId={id} />}
  </div>;
}

export default function IntegrationsPage() {
  return <AuthGate permission="campaigns.view">
    <AppShell title="Integrations" breadcrumb="Workspace / Integrations"><CampaignProviderSelection /></AppShell>
  </AuthGate>;
}
