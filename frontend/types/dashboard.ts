export interface AudienceGrowthData {
  month: string;
  count: number;
  displayValue: string;
}

export interface AudienceLanguageData {
  language: string;
  nativeName: string;
  percentage: number;
  count: number;
}

export interface AudienceStateData {
  state: string;
  count: number;
  displayCount: string;
  percentage: number;
}

export type CampaignStatus = "Approved" | "Cancelled" | "In Review" | "Draft" | "Scheduled" | "Active" | "Completed";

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
  SCHEDULED?: number;
  ACTIVE?: number;
  COMPLETED?: number;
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
  pending_user_approval_count?: number;
}

export interface DashboardEngagementTotals {
  confirmed_reach: number;
  engagement: { visit: number; feedback: number; participate: number };
}
