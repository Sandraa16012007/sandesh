import type { BadgeVariant } from "@/components/ui/badge";
import type { AudienceGender } from "@/types/audience";

export const AUDIENCE_PAGE_SIZE_OPTIONS = [10, 20, 50, 100];

export const AUDIENCE_GENDER_VALUES: AudienceGender[] = [
  "MALE",
  "FEMALE",
  "OTHER",
  "PREFER_NOT_TO_SAY",
];

export const AUDIENCE_GENDER_LABELS: Record<string, string> = {
  MALE: "Male",
  FEMALE: "Female",
  OTHER: "Other",
  PREFER_NOT_TO_SAY: "Prefer not to say",
};

export const AUDIENCE_GENDER_OPTIONS = AUDIENCE_GENDER_VALUES.map((value) => ({
  value,
  label: AUDIENCE_GENDER_LABELS[value],
}));

export const AUDIENCE_STATUS_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "true", label: "Active" },
  { value: "false", label: "Inactive" },
];

export const AUDIENCE_OPT_OUT_OPTIONS = [
  { value: "", label: "All recipients" },
  { value: "false", label: "Not opted out" },
  { value: "true", label: "Opted out" },
];

export const AUDIENCE_ORDERING_LABELS: Record<string, string> = {
  full_name: "Name",
  created_at: "Date added",
  date_of_birth: "Date of birth",
  state: "State",
};

export const STATUS_BADGE_VARIANTS: Record<string, BadgeVariant> = {
  active: "success",
  inactive: "neutral",
  opted_out: "danger",
  consented: "success",
  no_consent: "warning",
};

export function getGenderLabel(gender: AudienceGender | null | undefined): string {
  if (!gender) return "Not specified";
  return AUDIENCE_GENDER_LABELS[gender] ?? gender;
}

export function getAudienceStatusLabel(isActive: boolean): string {
  return isActive ? "Active" : "Inactive";
}
