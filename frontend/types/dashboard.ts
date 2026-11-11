export interface KPICardData {
  id: string;
  title: string;
  value: string;
  subtext: string;
  change?: string;
  changeType?: "positive" | "negative" | "neutral";
  badgeText?: string;
  iconName?: string;
}

export interface AudienceGrowthData {
  month: string;
  count: number;
  displayValue: string;
}

export interface AudienceLanguageData {
  language: string;
  nativeName: string;
  percentage: number;
  color?: string;
}

export interface AudienceStateData {
  state: string;
  count: number;
  displayCount: string;
  percentage: number;
}

export interface CampaignOverviewData {
  approved: number;
  inReview: number;
  draft: number;
  totalPlanned: number;
  activeChannels: string[];
  deliveryTarget: number;
}

export type CampaignStatus = "Approved" | "Pending" | "In Review" | "Draft";

export interface RecentCampaign {
  id: string;
  name: string;
  department: string;
  targetAudience: string;
  status: CampaignStatus;
  updatedAt: string;
}

export interface PendingApproval {
  id: string;
  name: string;
  department: string;
  appliedTime: string;
  initials: string;
}

export type SystemStatusType = "Online" | "Connected" | "Healthy" | "Degraded" | "Offline";

/**
 * Shape of GET /api/v1/dashboard/summary (backend contract, snake_case).
 * Values are real counts from the API — zero/empty in Milestone 1 until
 * audience, campaigns and templates exist.
 */
export interface DashboardSummaryByStatus {
  DRAFT: number;
  PENDING_APPROVAL: number;
  APPROVED: number;
  CANCELLED: number;
}

export interface DashboardSummaryResponse {
  audience: {
    total: number;
    active: number;
    eligible: number;
  };
  campaigns: {
    total: number;
    by_status: DashboardSummaryByStatus;
  };
  templates: {
    total: number;
    active: number;
  };
  languages_covered: number;
  audience_by_language: AudienceLanguageData[];
  audience_by_state: AudienceStateData[];
  audience_growth: AudienceGrowthData[];
  recent_campaigns: RecentCampaign[];
  /**
   * Pending approvals — administrator-only information. Absent from responses
   * to users without the users.manage permission.
   */
  awaiting_approval?: PendingApproval[];
}

export interface SystemStatus {
  service: string;
  status: SystemStatusType;
  variant: "success" | "warning" | "error" | "teal";
}

export interface CurrentUser {
  name: string;
  initials: string;
  role: string;
  department?: string;
  avatarUrl?: string;
}

export interface DashboardSummary {
  currentUser: CurrentUser;
  kpis: KPICardData[];
  growth: AudienceGrowthData[];
  languages: AudienceLanguageData[];
  states: AudienceStateData[];
  campaignOverview: CampaignOverviewData;
  recentCampaigns: RecentCampaign[];
  /**
   * Pending approvals (administrator-only). Only present in API responses for
   * users with the users.manage permission; absent for other roles.
   */
  pendingApprovals?: PendingApproval[];
  systemStatuses: SystemStatus[];
}
