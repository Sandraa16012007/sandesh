import type { ChannelVariant, GenerateCampaignContentResponse } from "./campaigns";
import type { ChannelHint } from "./templates";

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

export type AnalysisLanguage = "en" | TranslationLanguage;
export type PrimaryCopy = Pick<GeneratedDraft, "subject" | "content">;

export interface PersonalizedDraft extends Omit<GeneratedDraft, "status" | "operation"> {
  status: "PERSONALIZED";
  operation: "personalize";
  personalization_source_id: number;
  source_version: number;
  source_hash: string;
  segment_id: number;
  audience_profile: { group: string; basis: "general" | "aggregate" | "segment_filter" };
  method: "local";
}

export type PersonalizationPage = Omit<DraftPage, "results"> & { results: PersonalizedDraft[] };

export interface ToneFinding {
  level: "low" | "moderate" | "high" | "undetermined";
  evidence: string;
  guidance: string;
}

export type ToneReport = Record<"urgency" | "formality" | "clarity" | "empathy" | "actionable_language", ToneFinding>;

export interface ContentAnalysis {
  content_id: number;
  source_hash: string;
  cached: boolean;
  rules_version: number;
  language: AnalysisLanguage;
  sentiment: {
    label: "positive" | "neutral" | "negative" | "mixed" | "undetermined";
    method: "multilingual_model" | "english_rules" | "translated_english_rules" | "unavailable";
    confidence: number | null;
    confidence_kind: "uncalibrated_model_score" | null;
    model: string | null;
    revision: string | null;
    analysis_language: AnalysisLanguage;
    limitations: string[];
  };
  tone: ToneReport;
  suggestions: { code: string; guidance: string; auto_applicable: boolean }[];
  limitations: string[];
}

export type OptimizationOptions =
  | { method: "local" | "gemini" }
  | { method: "manual"; parent_id?: number; copy: PrimaryCopy };

export interface OptimizedDraft extends Omit<GeneratedDraft, "status" | "operation"> {
  status: "OPTIMIZED";
  operation: "optimize";
  optimization_source_id: number;
  source_version: number;
  source_hash: string;
  language: AnalysisLanguage;
  method: OptimizationOptions["method"];
  comparison: {
    before_content_id: number;
    before: PrimaryCopy;
    after: PrimaryCopy;
    changed_fields: (keyof PrimaryCopy)[];
    before_tone: ToneReport | null;
    after_tone: ToneReport | null;
  };
}

export type OptimizationPage = Omit<DraftPage, "results"> & { results: OptimizedDraft[] };

export interface StudioPage<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type ReviewCandidate = PrimaryCopy & {
  id: number;
  version: number;
  kind: "DRAFT" | "TRANSLATION" | "PERSONALIZATION" | "OPTIMIZATION";
  language: string;
  campaign_title: string;
  variants: Omit<ChannelVariant, "char_count">[];
  stale: boolean;
  created_at: string;
  translation_review_status: TranslationReviewStatus | null;
  translation_source_id: number | null;
  translation_id: number | null;
};

export type QualitySeverity = "PASS" | "WARNING" | "BLOCKED";
export interface QualityFinding {
  code: string;
  status: QualitySeverity;
  field: string;
  reason: string;
  recommendation: string;
}

export interface ContentReview {
  id: number;
  content_id: number;
  content_version: number;
  status: "CHECKED" | "PENDING_REVIEW" | "APPROVED" | "CHANGES_REQUESTED";
  stale: boolean;
  checked_at: string;
  submitted_by: number | null;
  submitted_at: string | null;
  submission_comment: string;
  reviewed_by: number | null;
  reviewed_at: string | null;
  reviewer_comment: string;
  report: { language: string; status: QualitySeverity; policy_fingerprint: string; findings: QualityFinding[] };
}

export interface ContentReviewEvent {
  id: number;
  action: "content.quality_check" | "content.review_submit" | "content.review_approve" | "content.review_reject"
    | "content.review_template_link";
  actor_id: number | null;
  review_id: number;
  created_at: string;
  template_id: number | null;
}

export type ReviewedTemplateInput = ({ name: string } | { template_id: number }) & {
  channel_hint: ChannelHint;
  is_default: boolean;
};

export interface ReviewedTemplateLink {
  content_review_id: number | null;
  template_id: number;
  template_name: string;
  language: string;
  language_name: string;
  is_default: boolean;
}
