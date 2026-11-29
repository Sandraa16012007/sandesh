"use client";

import { ContentWorkspace } from "@/features/ai-studio/content-workspace";
import type { Campaign } from "@/types/campaigns";

export function CampaignAiPanel({ campaign }: { campaign: Campaign }) {
  return <ContentWorkspace key={campaign.id} campaign={campaign} campaignMode />;
}
