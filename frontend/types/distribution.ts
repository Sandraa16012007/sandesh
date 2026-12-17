export const DISTRIBUTION_CHANNELS = ["EMAIL", "SMS", "WHATSAPP", "PUSH"] as const;
export type DistributionChannel = (typeof DISTRIBUTION_CHANNELS)[number];
export type Cadence = "ONCE" | "DAILY" | "WEEKLY";
export type RunStatus = "SCHEDULED" | "ACTIVE" | "COMPLETED" | "CANCELLED" | "MISSED";

export const DELIVERY_STATUSES = [
  "PENDING", "SENDING", "RETRYING", "ACCEPTED", "DELIVERED", "SIMULATED", "UNKNOWN", "FAILED", "SKIPPED", "CANCELLED",
] as const;
export type DeliveryStatus = (typeof DELIVERY_STATUSES)[number];

export interface ProviderReadiness {
  provider: string;
  mode: "local" | "live" | "disabled";
  ready: boolean;
  reason_code: string;
  live_daily_cap: number | null;
  allowlist_configured: boolean | null;
  engagement_link_enabled?: boolean;
}

export type Readiness = Record<DistributionChannel, ProviderReadiness>;

export interface ChannelReach {
  reachable_count: number;
  preferred_count: number;
  fallback_count: number;
  sms_segments: number;
  by_selected_language: Record<string, number>;
  excluded_by_reason: Record<string, number>;
  missing_languages?: Record<string, number>;
  missing_placeholders?: Record<string, number>;
}

export interface ReachEstimate {
  eligible_segment_count: number;
  unique_reachable_count: number;
  estimated_at: string;
  channels: Partial<Record<DistributionChannel, ChannelReach>>;
  missing_languages?: Record<string, number>;
  missing_english_channels?: DistributionChannel[];
}

export interface SchedulePayload {
  channels: DistributionChannel[];
  scheduled_at?: string;
  cadence?: Cadence;
  occurrence_count?: number;
  fallback_to_english?: boolean;
}

export interface DistributionRun {
  id: number;
  schedule_id: number;
  ordinal: number;
  channels: DistributionChannel[];
  scheduled_at: string;
  status: RunStatus;
  reason_code: string;
  membership_resolved_at: string | null;
  membership_count: number | null;
  finished_at: string | null;
}

export interface DistributionRunDetail extends DistributionRun {
  delivery_totals: Partial<Record<DeliveryStatus, number>>;
  schedule_cancellable: boolean;
}

export interface DistributionSchedule {
  id: number;
  cadence: Cadence;
  occurrences: DistributionRun[];
}

export interface DeliveryAttempt {
  number: number;
  provider: string;
  status: DeliveryStatus;
  reason_code: string;
  started_at: string;
  finished_at: string | null;
  transient_failure: boolean;
}

export interface DistributionDelivery {
  id: number;
  channel: DistributionChannel;
  status: DeliveryStatus;
  reason_code: string;
  preferred_language: string;
  selected_language: string;
  selection: "PREFERRED" | "DEFAULT" | "";
  sms_encoding: string;
  sms_segments: number | null;
  attempt_count: number;
  attempts: DeliveryAttempt[];
  created_at: string;
  updated_at: string;
  accepted_at: string | null;
  delivered_at: string | null;
  next_attempt_at: string | null;
  retry_available: boolean;
  missing_placeholders?: string[];
}

export interface DeliveryContent {
  channel: DistributionChannel;
  outcome: DeliveryStatus;
  attempt_number: number | null;
  provider: string | null;
  payload: { subject: string; body: string; language: string; masked_destination: string | null } | null;
  mock_engagement_available?: boolean;
}

export type EngagementMetric = "visit" | "feedback" | "participate" | "unsubscribe" | "provider_open" | "proxy_open" | "provider_click";
export interface EngagementSummary {
  campaign_id: number;
  run_id: number | null;
  as_of: string;
  metrics: Record<EngagementMetric, number>;
  unique_engaged_recipients: number;
  delivery: { channel: DistributionChannel; selected_language: string; status: DeliveryStatus; count: number }[];
  by_language: { channel: DistributionChannel; language: string; kind: EngagementMetric; count: number }[];
  coverage: { channel: DistributionChannel; language: string; providers: string[]; tracked_actions: boolean }[];
  ratings: Record<string, number>;
  sentiment: Record<string, number>;
  sentiment_labels: Record<string, number>;
  availability: { tracked_actions: boolean; provider_open_events: boolean };
}

export interface DistributionPage<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface DeliveryFilters {
  channel?: DistributionChannel;
  status?: DeliveryStatus;
  selected_language?: string;
  reason_code?: string;
}

export interface ProbeResult {
  provider: string;
  result: "dry_run" | "accepted" | "simulated" | "failed";
  reason_code?: string;
  provider_message_id?: string;
}
