// Audience management types — matches PRD Sections 9.5 and 10.7 backend contract.

export type AudienceGender =
  | "MALE"
  | "FEMALE"
  | "OTHER"
  | "PREFER_NOT_TO_SAY"
  | "";

export type AudienceSource = "MANUAL" | "CSV_IMPORT";

export interface LanguageReference {
  code: string;
  name: string;
  native_name?: string;
  is_rtl?: boolean;
}

export interface StateReference {
  id: number;
  code?: string;
  name: string;
}

export interface DistrictReference {
  id: number;
  name: string;
  state_id: number;
}

export interface OccupationReference {
  id: number;
  name: string;
}

export interface DepartmentReference {
  id: number;
  name: string;
  code?: string;
}

export interface AudienceMemberListItem {
  id: number;
  full_name: string;
  email: string | null;
  phone: string | null;
  age: number | null;
  gender: AudienceGender | null;
  preferred_language: LanguageReference | null;
  state: StateReference | null;
  district: DistrictReference | null;
  city: string;
  occupation: OccupationReference | null;
  department: DepartmentReference | null;
  designation: string;
  organization_name: string;
  is_active: boolean;
  is_unsubscribed: boolean;
  consent_given: boolean;
  consent_email: boolean;
  consent_sms: boolean;
  consent_whatsapp: boolean;
  consent_push: boolean;
  source: AudienceSource;
  created_at: string;
  updated_at: string;
}

export interface AudienceMember extends AudienceMemberListItem {
  date_of_birth: string | null;
  consent_source: string;
  consent_recorded_at: string | null;
  deactivated_at: string | null;
  unsubscribed_at: string | null;
  engagement_score: number | null;
  last_engaged_at: string | null;
  created_by: number | null;
}

export interface AudienceLanguageStat {
  code: string;
  name: string;
  count: number;
}

export interface AudienceStateStat {
  id: number;
  name: string;
  count: number;
}

export interface AudienceStats {
  total: number;
  active: number;
  inactive: number;
  opted_out: number;
  no_consent: number;
  by_language: AudienceLanguageStat[];
  by_state: AudienceStateStat[];
}

export interface AudienceMemberParams {
  search?: string;
  state?: number | string;
  district?: number | string;
  city?: string;
  language?: string;
  gender?: AudienceGender;
  occupation?: number | string;
  department?: number | string;
  age_min?: number | string;
  age_max?: number | string;
  is_active?: boolean | string;
  consent_given?: boolean | string;
  is_unsubscribed?: boolean | string;
  source?: AudienceSource | "";
  created_from?: string;
  created_to?: string;
  page?: number;
  page_size?: number;
  ordering?: string;
}

export interface CreateAudiencePayload {
  full_name: string;
  email?: string | null;
  phone?: string | null;
  date_of_birth?: string | null;
  gender?: AudienceGender | null;
  preferred_language: string;
  state: number;
  district?: number | null;
  city?: string;
  occupation?: number | null;
  department?: number | null;
  designation?: string;
  organization_name?: string;
  consent_given?: boolean;
  consent_source?: string;
  consent_recorded_at?: string | null;
  consent_email?: boolean;
  consent_sms?: boolean;
  consent_whatsapp?: boolean;
  consent_push?: boolean;
  is_active?: boolean;
}

export type UpdateAudiencePayload = Partial<CreateAudiencePayload>;

export interface PaginatedAudience {
  count: number;
  next: string | null;
  previous: string | null;
  results: AudienceMemberListItem[];
}

// CSV import -----------------------------------------------------------------
export type ImportJobStatus =
  | "QUEUED"
  | "PROCESSING"
  | "COMPLETED"
  | "COMPLETED_WITH_ERRORS"
  | "FAILED";

export interface ImportJob {
  id: number;
  file_name: string;
  status: ImportJobStatus;
  status_display: string;
  consent_confirmed: boolean;
  consent_source: string;
  total_rows: number;
  processed_rows: number;
  created_count: number;
  duplicate_count: number;
  error_count: number;
  progress_percent: number;
  failure_message: string;
  uploaded_by: number | null;
  uploaded_by_name: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface ImportRowError {
  id: number;
  row_number: number;
  field: string;
  error_code: string;
  message: string;
}

export interface PaginatedImportJobs {
  count: number;
  next: string | null;
  previous: string | null;
  results: ImportJob[];
}

export interface PaginatedImportRowErrors {
  count: number;
  next: string | null;
  previous: string | null;
  results: ImportRowError[];
}

export interface ImportJobParams {
  status?: ImportJobStatus | "";
  page?: number;
  page_size?: number;
}

export interface UploadImportPayload {
  file: File;
  consent_confirmed: boolean;
  consent_source: string;
}

// Master data selectors -------------------------------------------------------
export interface Language {
  code: string;
  name: string;
  native_name: string;
  script: string;
  is_rtl: boolean;
  is_active: boolean;
  sort_order: number;
}

export interface State {
  id: number;
  code: string;
  name: string;
  type: "STATE" | "UT";
}

export interface District {
  id: number;
  state_id: number;
  state_code?: string;
  state_name?: string;
  name: string;
  lgd_code: string | null;
}

export interface Occupation {
  id: number;
  name: string;
  sort_order: number;
  is_active: boolean;
}

export interface Department {
  id: number;
  name: string;
  code: string;
  organization_id: number;
  parent_id: number | null;
  is_active: boolean;
}
