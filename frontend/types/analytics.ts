export interface AnalyticsRateMetric {
  state: "measured" | "no_eligible_data" | "unavailable";
  numerator: number | null;
  denominator: number | null;
  candidate_messages: number;
  value: number | null;
}

export interface AnalyticsSentiment {
  statuses: {
    classified: number;
    unclassified: number;
    pending: number;
    failed: number;
  };
  labels: {
    positive: number;
    neutral: number;
    negative: number;
    mixed: number;
  };
}

export interface AnalyticsRollup {
  messages: number;
  delivery_statuses: Record<string, number>;
  confirmed_reach: number;
  confirmed_deliveries: number;
  provider_accepted: number;
  accepted_only: number;
  fallback_messages: number;
  engagement: {
    provider_open: number;
    proxy_open: number;
    visit: number;
    feedback: number;
    participate: number;
  };
  rates: {
    open_rate: AnalyticsRateMetric;
    proxy_open_rate: AnalyticsRateMetric;
    ctr: AnalyticsRateMetric;
    response_rate: AnalyticsRateMetric;
    participation_rate: AnalyticsRateMetric;
  };
  sentiment: AnalyticsSentiment;
}

export interface AnalyticsTotals extends AnalyticsRollup {
  targeted_recipients: number;
}

export interface ChannelBreakdownItem extends AnalyticsRollup {
  channel: string;
}

export interface LanguageBreakdownItem extends AnalyticsRollup {
  sent_language: string | null;
}

export interface ProviderModeBreakdownItem extends AnalyticsRollup {
  provider_mode: string;
}

export interface DateBreakdownItem extends AnalyticsRollup {
  date: string;
}

export interface CampaignBreakdownItem extends AnalyticsRollup {
  campaign_id: number;
  campaign_code: string;
  campaign_title: string;
  campaign_status: string;
  audience_count_snapshot: number | null;
  targeted_recipients: number;
}

export interface RunBreakdownItem extends AnalyticsRollup {
  campaign_id: number;
  run_id: number;
}

export interface AnalyticsQueryParams {
  campaign_id?: number;
  run_id?: number;
  start_date?: string;
  end_date?: string;
  channel?: string;
  sent_language?: string;
  provider_mode?: string;
}

export interface CampaignAnalyticsResponse {
  as_of: string;
  timezone: string;
  date_basis: string;
  filters: AnalyticsQueryParams;
  totals: AnalyticsTotals;
  by_channel: ChannelBreakdownItem[];
  by_sent_language: LanguageBreakdownItem[];
  by_provider_mode: ProviderModeBreakdownItem[];
  by_date: DateBreakdownItem[];
  by_campaign: CampaignBreakdownItem[];
  by_run: RunBreakdownItem[];
}
