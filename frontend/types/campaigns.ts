// Campaign types — matches backend contract (PRD Sections 9.8, 10.10).

export type CampaignStatus =
  | "DRAFT"
  | "PENDING_APPROVAL"
  | "APPROVED"
  | "SCHEDULED"
  | "ACTIVE"
  | "COMPLETED"
  | "CANCELLED";

export type CampaignCategory =
  | "PUBLIC_AWARENESS"
  | "HEALTH_AWARENESS"
  | "EMERGENCY_ALERT"
  | "EDUCATIONAL_NOTIFICATION"
  | "ORGANIZATIONAL_ANNOUNCEMENT";

export interface CampaignCategoryLabel {
  value: CampaignCategory;
  label: string;
}

export interface CampaignStatusLog {
  id: number;
  from_status: string;
  to_status: string;
  action: string;
  actor: number | null;
  actor_name: string;
  note: string;
  created_at: string;
}

export interface CampaignLinkedTemplate {
  template_id: number;
  template_name?: string;
  channel_hint?: string;
  language: string;
  language_name: string;
  is_default: boolean;
  subject_snapshot: string;
  content_snapshot: string;
  snapshot_at: string | null;
}

export interface Campaign {
  id: number;
  code: string;
  title: string;
  description: string;
  category: CampaignCategory;
  category_display: string;
  objectives: string;
  segment: number | null;
  segment_name: string | null;
  segment_live_count: number | null;
  start_at: string | null;
  end_at: string | null;
  status: CampaignStatus;
  status_display: string;
  submitted_at: string | null;
  approved_by: number | null;
  approved_by_name: string | null;
  approved_at: string | null;
  status_reason: string;
  audience_count_snapshot: number | null;
  linked_templates: CampaignLinkedTemplate[];
  template_snapshot_status:
    | "captured"
    | "deferred_day_5"
    | "not_applicable";
  status_logs: CampaignStatusLog[];
  created_by: number | null;
  created_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedCampaign {
  count: number;
  next: string | null;
  previous: string | null;
  results: Campaign[];
}

export interface CampaignParams {
  status?: string;
  category?: string;
  created_by?: number;
  start_from?: string;
  start_to?: string;
  end_from?: string;
  end_to?: string;
  search?: string;
  page?: number;
  page_size?: number;
  ordering?: string;
}

export interface CreateCampaignPayload {
  title: string;
  description: string;
  category: CampaignCategory;
  objectives: string;
  segment: number | null;
  start_at: string | null;
  end_at: string | null;
}

export type UpdateCampaignPayload = Partial<CreateCampaignPayload>;

export type SubmitCampaignPayload = Record<string, never>;
export type ApproveCampaignPayload = Record<string, never>;
export interface RejectCampaignPayload {
  reason: string;
}
export interface RevertCampaignPayload {
  reason: string;
}
export interface CancelCampaignPayload {
  reason: string;
}

export interface CampaignAction {
  key: string;
  label: string;
  variant: "primary" | "secondary" | "danger" | "outline";
  disabled: boolean;
  reasonRequired?: boolean;
  requiresTemplate?: boolean;
  templateBlockedMessage?: string;
}

export interface CampaignTemplateLinkPayload {
  template_id: number;
  language: string;
  is_default?: boolean;
}

// AI Content Generation types (Milestone 2 Phase 2)
export interface GenerateCampaignContentPayload {
  instructions?: string;
  action_type?: "generate" | "regenerate" | "shorten" | "expand";
  channels?: string[];
  tone?: string;
}

export interface ChannelVariant {
  channel: "EMAIL" | "SMS" | "WHATSAPP" | "PUSH" | "WEB";
  subject?: string | null;
  content: string;
  char_count: number;
}

export interface GenerateCampaignContentResponse {
  campaign_title: string;
  subject: string;
  content: string;
  variants: ChannelVariant[];
  placeholders: string[];
  category: string;
  estimated_reading_time_seconds: number;
  provider: string;
  model: string;
  metadata?: Record<string, unknown>;
}

