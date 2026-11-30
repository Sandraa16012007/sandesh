// Template types — matches backend contract (PRD Section 15, Day 5).

export type TemplateCategory =
  | "PUBLIC_AWARENESS"
  | "HEALTH_AWARENESS"
  | "EMERGENCY_ALERT"
  | "EDUCATIONAL_NOTIFICATION"
  | "ORGANIZATIONAL_ANNOUNCEMENT";

export type ChannelHint = "ANY" | "EMAIL" | "SMS" | "WHATSAPP";

export interface MessageTemplate {
  id: number;
  name: string;
  category: TemplateCategory;
  category_display: string;
  language: string; // language code e.g. "hi", "en"
  language_name: string;
  channel_hint: ChannelHint;
  channel_hint_display: string;
  subject: string;
  content: string;
  is_active: boolean;
  requires_content_review?: boolean;
  created_by: number | null;
  created_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedTemplate {
  count: number;
  next: string | null;
  previous: string | null;
  results: MessageTemplate[];
}

export interface TemplateParams {
  search?: string;
  category?: string;
  language?: string;
  channel_hint?: string;
  is_active?: boolean | string;
  page?: number;
  page_size?: number;
}

export interface CreateTemplatePayload {
  name: string;
  category: TemplateCategory;
  language: string;
  channel_hint: ChannelHint;
  subject?: string;
  content: string;
}

export type UpdateTemplatePayload = Partial<CreateTemplatePayload>;

export interface TemplatePreviewResponse {
  template_id: number;
  template_name?: string;
  language: string;
  language_name?: string;
  channel_hint: string;
  subject: string;
  content: string;
  missing_values: string[];
  is_snapshot: boolean;
}

export interface PlaceholderInfo {
  name: string;
  description: string;
}
