import {
  KPICardData,
  AudienceGrowthData,
  AudienceLanguageData,
  AudienceStateData,
  CampaignOverviewData,
  RecentCampaign,
  PendingApproval,
  SystemStatus,
  CurrentUser,
  DashboardSummary,
} from "@/types/dashboard";

export const mockCurrentUser: CurrentUser = {
  name: "Dr. Rajesh Sharma",
  initials: "RS",
  role: "Chief Communication Officer",
  department: "National Health & Welfare Command",
};

export const mockKPICards: KPICardData[] = [
  {
    id: "total-audience",
    title: "Total Audience",
    value: "12,450",
    subtext: "vs last mo",
    change: "+8.4%",
    changeType: "positive",
    iconName: "Audience",
  },
  {
    id: "active-campaigns",
    title: "Active Campaigns",
    value: "08",
    subtext: "3 in review",
    badgeText: "3 in review",
    iconName: "Campaigns",
  },
  {
    id: "saved-segments",
    title: "Saved Segments",
    value: "24",
    subtext: "Rural & Urban cohorts",
    iconName: "Segments",
  },
  {
    id: "message-templates",
    title: "Message Templates",
    value: "36",
    subtext: "14 Multilingual",
    iconName: "Templates",
  },
  {
    id: "pending-approvals",
    title: "Pending Approvals",
    value: "05",
    subtext: "Action needed",
    badgeText: "Action needed",
    iconName: "ShieldAlert",
  },
];

export const mockAudienceGrowth: AudienceGrowthData[] = [
  { month: "Jan", count: 2000, displayValue: "2k" },
  { month: "Feb", count: 4800, displayValue: "4.8k" },
  { month: "Mar", count: 6200, displayValue: "6.2k" },
  { month: "Apr", count: 8500, displayValue: "8.5k" },
  { month: "May", count: 11000, displayValue: "11k" },
  { month: "Jun", count: 12450, displayValue: "12,450" },
];

export const mockAudienceLanguages: AudienceLanguageData[] = [
  { language: "Hindi", nativeName: "हिन्दी", percentage: 38, color: "#6D4FD3" },
  { language: "English", nativeName: "English", percentage: 22, color: "#8F72E8" },
  { language: "Bengali", nativeName: "বাংলা", percentage: 15, color: "#70D8FB" },
  { language: "Tamil", nativeName: "தமிழ்", percentage: 12, color: "#2B366D" },
  { language: "Telugu", nativeName: "తెలుగు", percentage: 8, color: "#A78BFA" },
  { language: "Others", nativeName: "MR, GU, KN", percentage: 5, color: "#CBD5E1" },
];

export const mockAudienceStates: AudienceStateData[] = [
  { state: "Uttar Pradesh", count: 3840, displayCount: "3,840", percentage: 31 },
  { state: "Maharashtra", count: 2910, displayCount: "2,910", percentage: 23 },
  { state: "West Bengal", count: 2150, displayCount: "2,150", percentage: 17 },
  { state: "Tamil Nadu", count: 1820, displayCount: "1,820", percentage: 15 },
  { state: "Andhra Pradesh & Telangana", count: 1730, displayCount: "1,730", percentage: 14 },
];

export const mockCampaignOverview: CampaignOverviewData = {
  approved: 16,
  inReview: 5,
  draft: 8,
  totalPlanned: 29,
  activeChannels: ["SMS", "IVR"],
  deliveryTarget: 99.4,
};

export const mockRecentCampaigns: RecentCampaign[] = [
  {
    id: "camp-001",
    name: "National Health Awareness Drive",
    department: "Public Health",
    targetAudience: "Rural Health Workers & PHCs",
    status: "Approved",
    updatedAt: "2h ago",
  },
  {
    id: "camp-002",
    name: "Digital Literacy Initiative",
    department: "Education",
    targetAudience: "Secondary School Students & Teachers",
    status: "Pending",
    updatedAt: "Yesterday",
  },
  {
    id: "camp-003",
    name: "Clean Water Awareness Campaign",
    department: "Jal Shakti",
    targetAudience: "District Panchayats (Tier 2/3)",
    status: "In Review",
    updatedAt: "3d ago",
  },
  {
    id: "camp-004",
    name: "Education for Every Child",
    department: "Child Welfare",
    targetAudience: "Urban Slums & Primary Enrolment",
    status: "Draft",
    updatedAt: "5d ago",
  },
];

export const mockPendingApprovals: PendingApproval[] = [
  {
    id: "appr-001",
    name: "Sunita Deshmukh",
    department: "Ministry of Education, State Cell",
    appliedTime: "Today, 09:35 AM",
    initials: "SD",
  },
  {
    id: "appr-002",
    name: "Vikramaditya Sen",
    department: "District Collectorate, Nadia",
    appliedTime: "Yesterday, 04:30 PM",
    initials: "VS",
  },
  {
    id: "appr-003",
    name: "Dr. Ananya Iyer",
    department: "PHC Coordinator, Tirunelveli",
    appliedTime: "2 days ago",
    initials: "AI",
  },
];

export const mockSystemStatuses: SystemStatus[] = [
  {
    service: "Application",
    status: "Online",
    variant: "success",
  },
  {
    service: "Database",
    status: "Connected",
    variant: "teal",
  },
  {
    service: "Redis",
    status: "Healthy",
    variant: "teal",
  },
];

export const mockDashboardData: DashboardSummary = {
  currentUser: mockCurrentUser,
  kpis: mockKPICards,
  growth: mockAudienceGrowth,
  languages: mockAudienceLanguages,
  states: mockAudienceStates,
  campaignOverview: mockCampaignOverview,
  recentCampaigns: mockRecentCampaigns,
  pendingApprovals: mockPendingApprovals,
  systemStatuses: mockSystemStatuses,
};
