// Segment types — matches backend contract (PRD Sections 9.7, 9.7.1 and 10.8).
import type { AudienceMemberListItem } from "./audience";

export type SegmentGender =
  | "MALE"
  | "FEMALE"
  | "OTHER"
  | "PREFER_NOT_TO_SAY";

export interface SegmentEngagementFilter {
  min_score?: number | null;
  max_score?: number | null;
  engaged_within_days?: number | null;
  never_engaged?: boolean | null;
}

export interface SegmentFilters {
  age_min?: number;
  age_max?: number;
  genders?: SegmentGender[];
  languages?: string[];
  state_ids?: number[];
  district_ids?: number[];
  cities?: string[];
  occupation_ids?: number[];
  department_ids?: number[];
  include_sub_departments?: boolean;
  engagement?: SegmentEngagementFilter;
}

export interface SegmentRules {
  version: number;
  filters: SegmentFilters;
}

export interface Segment {
  id: number;
  name: string;
  description: string;
  rules: SegmentRules;
  rules_version: number;
  is_active: boolean;
  last_count: number | null;
  last_count_at: string | null;
  created_by: number | null;
  created_by_name: string;
  created_at: string;
  updated_at: string;
  rules_summary?: string;
}

export interface SegmentPreview {
  count: number;
  by_language: Array<{ code: string; name: string; count: number }>;
  by_state: Array<{ id: number; name: string; count: number }>;
  reach_by_channel: { email: number; sms: number; whatsapp: number };
}

export interface PaginatedSegment {
  count: number;
  next: string | null;
  previous: string | null;
  results: Segment[];
}

export interface CreateSegmentPayload {
  name: string;
  description: string;
  rules: SegmentRules;
  is_active?: boolean;
}

export type UpdateSegmentPayload = Partial<CreateSegmentPayload>;

// Reuse the audience list item for the members sample (masking applied by the
// backend for the Communication Team role).
export type SegmentMember = AudienceMemberListItem;

export interface SegmentMembersResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: SegmentMember[];
}

export interface SegmentParams {
  is_active?: boolean | string;
  search?: string;
  page?: number;
  page_size?: number;
  ordering?: string;
}
