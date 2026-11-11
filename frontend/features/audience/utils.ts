import type { AudienceMemberListItem } from "@/types/audience";

export function getInitials(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatLocation(member: AudienceMemberListItem): string {
  const parts = [member.city, member.district?.name, member.state?.name].filter(
    (part): part is string => Boolean(part && part.trim())
  );
  // Avoid repeating the same city/district name.
  return Array.from(new Set(parts)).join(", ") || "—";
}

export function formatConsentChannels(member: {
  consent_email: boolean;
  consent_sms: boolean;
  consent_whatsapp: boolean;
  consent_push: boolean;
}): string {
  const channels: string[] = [];
  if (member.consent_email) channels.push("Email");
  if (member.consent_sms) channels.push("SMS");
  if (member.consent_whatsapp) channels.push("WhatsApp");
  if (member.consent_push) channels.push("Push");
  return channels.length > 0 ? channels.join(", ") : "None";
}

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 KB";
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Trigger a browser download for an in-memory blob (template / error report). */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}


