"use client";

import React from "react";
import { CheckIcon, CloseIcon, ShieldAlertIcon } from "@/components/icons";

export type AlertTone = "success" | "error" | "info";

export interface InlineAlertProps {
  tone?: AlertTone;
  title?: string;
  children: React.ReactNode;
  onDismiss?: () => void;
  className?: string;
}

const TONE_STYLES: Record<
  AlertTone,
  { container: string; icon: string }
> = {
  success: {
    container: "bg-emerald-50 border-emerald-200 text-emerald-900",
    icon: "text-emerald-600",
  },
  error: {
    container: "bg-rose-50 border-rose-200 text-rose-900",
    icon: "text-rose-600",
  },
  info: {
    container: "bg-sky-50 border-sky-200 text-sky-900",
    icon: "text-sky-600",
  },
};

export function InlineAlert({
  tone = "info",
  title,
  children,
  onDismiss,
  className = "",
}: InlineAlertProps) {
  const styles = TONE_STYLES[tone];
  const Icon = tone === "success" ? CheckIcon : ShieldAlertIcon;

  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-xs sm:text-sm ${styles.container} ${className}`}
    >
      <Icon size={16} strokeWidth={2.4} className={`mt-0.5 shrink-0 ${styles.icon}`} />
      <div className="flex-1 min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        <div className={title ? "mt-0.5" : ""}>{children}</div>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="shrink-0 rounded-md p-0.5 opacity-60 hover:opacity-100 transition-opacity cursor-pointer"
        >
          <CloseIcon size={14} />
        </button>
      )}
    </div>
  );
}
