export const CAMPAIGN_PAGE_SIZE_OPTIONS = [10, 20, 50, 100];

export const CAMPAIGN_CATEGORIES: Array<{ value: string; label: string }> = [
  { value: "PUBLIC_AWARENESS", label: "Public Awareness" },
  { value: "HEALTH_AWARENESS", label: "Health Awareness" },
  { value: "EMERGENCY_ALERT", label: "Emergency Alert" },
  {
    value: "EDUCATIONAL_NOTIFICATION",
    label: "Educational Notification",
  },
  {
    value: "ORGANIZATIONAL_ANNOUNCEMENT",
    label: "Organizational Announcement",
  },
];

export const CAMPAIGN_STATUSES: Array<{ value: string; label: string }> = [
  { value: "DRAFT", label: "Draft" },
  { value: "PENDING_APPROVAL", label: "Pending Approval" },
  { value: "APPROVED", label: "Approved" },
  { value: "CANCELLED", label: "Cancelled" },
];

export const CAMPAIGN_STATUS_BADGE_VARIANT: Record<string, string> = {
  DRAFT: "neutral",
  PENDING_APPROVAL: "warning",
  APPROVED: "approved",
  CANCELLED: "danger",
};

export const ELIGIBILITY_NOTE =
  "Counts include only active, consented, non-opted-out recipients.";

export const TEMPLATE_REQUIRED_MESSAGE =
  "Add at least one message template before submitting this campaign for approval.";
