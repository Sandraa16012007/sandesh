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

export type TranslationLanguage = "hi" | "ml" | "bn" | "mr";
export type TranslationReviewStatus = "pending" | "approved" | "rejected";

export interface CampaignTranslation extends Omit<GeneratedDraft, "operation"> {
  operation: "translate" | "revise";
  translation_source_id: number;
  source_version: number;
  source_hash: string;
  language: TranslationLanguage;
  review_status: TranslationReviewStatus;
  review_notes: string;
  reviewed_at: string | null;
  reviewed_by_id: number | null;
  stale: boolean;
  is_latest: boolean;
}

export type TranslationPage = Omit<DraftPage, "results"> & { results: CampaignTranslation[] };
export type TranslationErrorCode =
  | "model_unavailable" | "text_too_long" | "translation_failed" | "translation_timeout"
  | "translation_busy" | "worker_interrupted" | "service_unavailable" | "invalid_source"
  | "stale_version" | "campaign_not_draft" | "model_changed";
export type TranslationResult =
  | { language: TranslationLanguage; status: "ok"; cached: boolean; translation_id: number }
  | { language: TranslationLanguage; status: "error"; code: TranslationErrorCode }
  | { language: TranslationLanguage; status: "queued" | "running" };

export interface TranslationJob {
  id: number;
  source_id: number;
  source_version: number;
  status: "queued" | "running" | "completed" | "failed";
  targets: TranslationLanguage[];
  results: TranslationResult[];
}

export interface TranslationRevision {
  channel?: ChannelVariant["channel"];
  subject?: string;
  content?: string;
}

export interface TranslationReview {
  review_status: Exclude<TranslationReviewStatus, "pending">;
  review_notes: string;
}
