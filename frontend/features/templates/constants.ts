import { TemplateCategory, ChannelHint, PlaceholderInfo } from "@/types/templates";

export const TEMPLATE_CATEGORIES: Array<{ value: TemplateCategory; label: string }> = [
  { value: "PUBLIC_AWARENESS", label: "Public Awareness" },
  { value: "HEALTH_AWARENESS", label: "Health Awareness" },
  { value: "EMERGENCY_ALERT", label: "Emergency Alert" },
  { value: "EDUCATIONAL_NOTIFICATION", label: "Educational Notification" },
  { value: "ORGANIZATIONAL_ANNOUNCEMENT", label: "Organizational Announcement" },
];

export const CHANNEL_HINTS: Array<{ value: ChannelHint; label: string }> = [
  { value: "ANY", label: "Any Channel" },
  { value: "EMAIL", label: "Email" },
  { value: "SMS", label: "SMS" },
  { value: "WHATSAPP", label: "WhatsApp" },
];

export const AVAILABLE_PLACEHOLDERS: PlaceholderInfo[] = [
  { name: "recipient_name", description: "Full name of the recipient" },
  { name: "email", description: "Recipient's email address" },
  { name: "city", description: "Recipient's city" },
  { name: "district", description: "Recipient's district" },
  { name: "state", description: "Recipient's state" },
  { name: "preferred_language", description: "Recipient's preferred language" },
  { name: "department", description: "Sender's department name" },
  { name: "organization_name", description: "Organization name" },
  { name: "campaign_title", description: "Title of the campaign" },
  { name: "contact_info", description: "Organization contact information" },
];

export const SAMPLE_PREVIEW_DATA: Record<string, string> = {
  recipient_name: "Priya Sharma",
  email: "priya.sharma@example.com",
  city: "Mumbai",
  district: "Mumbai Suburban",
  state: "Maharashtra",
  preferred_language: "Hindi",
  department: "Public Health Department",
  organization_name: "Government of Maharashtra",
  campaign_title: "Sample Campaign",
  contact_info: "1800-XXX-XXXX",
};

export const TEMPLATE_STATUS_BADGE_VARIANT: Record<string, string> = {
  true: "approved",
  false: "neutral",
};

export const INDIAN_LANGUAGES = [
  { code: "hi", name: "Hindi" },
  { code: "en", name: "English" },
  { code: "bn", name: "Bengali" },
  { code: "te", name: "Telugu" },
  { code: "mr", name: "Marathi" },
  { code: "ta", name: "Tamil" },
  { code: "ur", name: "Urdu" },
  { code: "gu", name: "Gujarati" },
  { code: "kn", name: "Kannada" },
  { code: "ml", name: "Malayalam" },
  { code: "or", name: "Odia" },
  { code: "pa", name: "Punjabi" },
  { code: "as", name: "Assamese" },
];

