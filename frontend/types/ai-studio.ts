import type { ChannelVariant, GenerateCampaignContentResponse } from "./campaigns";

export type StudioPromptType =
  | "awareness"
  | "announcement"
  | "emergency_alert"
  | "educational_notice"
  | "organizational_update";

export interface StudioGenerationOptions {
  prompt_type?: StudioPromptType;
  channels?: ChannelVariant["channel"][];
  instructions?: string;
  tone?: string;
}

export interface GeneratedDraft extends GenerateCampaignContentResponse {
  id: number;
  campaign_id: number;
  generation_request_id: number;
  author_id: number | null;
  parent_id: number | null;
  version: number;
  status: "DRAFT";
  operation: "generate" | "regenerate" | "revise";
  created_at: string;
  prompt_type?: StudioPromptType;
  prompt_version?: string;
}

export interface DraftPage {
  count: number;
  next: string | null;
  previous: string | null;
  results: GeneratedDraft[];
}

export interface DraftRevision {
  campaign_title?: string;
  subject?: string;
  content?: string;
  variants?: Omit<ChannelVariant, "char_count">[];
}
