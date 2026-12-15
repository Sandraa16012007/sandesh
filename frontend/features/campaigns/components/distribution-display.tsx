import React from "react";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import type { DeliveryStatus, DistributionChannel, ProviderReadiness, RunStatus } from "@/types/distribution";

export const controlClass = "w-full rounded-lg border border-[#E3E1F1] bg-white px-3 py-2 text-sm text-[#0F1222] focus-visible:outline-2 focus-visible:outline-[#6D4FD3] disabled:opacity-50";
export const labelClass = "block space-y-1.5 text-xs font-semibold text-[#5B607A]";
export const CHANNEL_LABEL: Record<DistributionChannel, string> = { EMAIL: "Email", SMS: "SMS", WHATSAPP: "WhatsApp", PUSH: "Push" };
export const SIMULATION_LABEL: Partial<Record<DistributionChannel, string>> = { SMS: "Mock SMS", WHATSAPP: "Mock WhatsApp", PUSH: "Mock Push" };
export const ZONES = { "Asia/Kolkata": "India (IST, UTC+05:30)", UTC: "UTC" } as const;
export type ScheduleZone = keyof typeof ZONES;

const states: Record<DeliveryStatus | RunStatus, [string, BadgeVariant]> = {
  PENDING: ["Pending", "neutral"], SENDING: ["Sending", "info"], RETRYING: ["Retry queued", "warning"],
  ACCEPTED: ["Provider accepted", "info"], DELIVERED: ["Delivered", "success"], SIMULATED: ["Simulated", "purple"],
  UNKNOWN: ["Unknown outcome", "warning"], FAILED: ["Failed", "danger"], SKIPPED: ["Skipped", "neutral"],
  CANCELLED: ["Cancelled", "neutral"], SCHEDULED: ["Scheduled", "pending"], ACTIVE: ["Active", "teal"],
  COMPLETED: ["Completed", "success"], MISSED: ["Missed", "warning"],
};

const reasons: Record<string, string> = {
  GLOBAL_OPT_OUT: "Globally opted out", MISSING_CONTACT: "Missing channel contact",
  CHANNEL_CONSENT_MISSING: "Channel consent missing", GENERAL_CONSENT_MISSING: "General consent missing",
  NO_COMPATIBLE_APPROVED_COPY: "No compatible approved copy", RENDER_FAILED: "Could not render approved copy",
  MISSING_APPROVED_TRANSLATION: "Missing approved translation", MISSING_REQUIRED_PLACEHOLDER: "Missing required placeholder",
  BLANK_EMAIL_SUBJECT: "Blank email subject", INVALID_EMAIL_SUBJECT: "Invalid email subject", BLANK_MESSAGE_BODY: "Blank message body",
  PROVIDER_OUTCOME_UNKNOWN: "Provider outcome could not be confirmed", ATTEMPT_LEASE_EXPIRED: "Worker lost before outcome was recorded",
  LIVE_CAP_REACHED: "Daily live cap reached", CATCH_UP_WINDOW_EXPIRED: "Outside the catch-up window",
};

const languages = new Intl.DisplayNames(["en"], { type: "language" });
export const languageName = (code: string) => /^[a-z]{2,3}$/i.test(code) ? languages.of(code) ?? code : code;
export const stateName = (value: DeliveryStatus | RunStatus) => states[value][0];
export const reasonName = (code: string) => reasons[code] ?? code.toLowerCase().replaceAll("_", " ").replace(/^./, letter => letter.toUpperCase());
const providerLabels: Record<string, string> = { mailpit: "Mailpit", mock: "Mock SMS", brevo: "Brevo", disabled: "Disabled" };
export const providerName = (provider: string) => providerLabels[provider] ?? provider;
export const formatInstant = (value: string, zone: ScheduleZone = "Asia/Kolkata") => new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium", timeStyle: "medium", timeZone: zone,
}).format(new Date(value));
export const scheduleInstant = (value: string, zone: ScheduleZone) => new Date(`${value}${zone === "UTC" ? "Z" : "+05:30"}`);

export function StatusBadge({ status }: { status: RunStatus | DeliveryStatus }) {
  return <Badge size="sm" variant={states[status][1]}>{stateName(status)}</Badge>;
}

export function ProviderBadge({ readiness, channel }: { readiness?: ProviderReadiness; channel?: DistributionChannel }) {
  if (!readiness) return <Badge size="sm">Checking provider</Badge>;
  const mode = readiness.mode === "live" ? "live" : readiness.mode === "local" ? "local" : "unavailable";
  return <Badge size="sm" variant={readiness.ready ? (mode === "live" ? "warning" : "teal") : "danger"}>
    {readiness.provider === "mock" && channel ? SIMULATION_LABEL[channel] : providerName(readiness.provider)} · {mode}
  </Badge>;
}

export function DistributionPanel({ title, action, children }: { title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return <section className="rounded-lg border border-[#E3E1F1] bg-white shadow-xs">
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E3E1F1] px-5 py-3.5">
      <h2 className="text-base font-semibold text-[#0F1222]">{title}</h2>{action}
    </div>
    <div className="space-y-4 p-5">{children}</div>
  </section>;
}
