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
  pendingApprovals: PendingApproval[];
  systemStatuses: SystemStatus[];
}
