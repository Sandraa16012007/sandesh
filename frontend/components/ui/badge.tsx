import React from "react";

export type BadgeVariant =
  | "approved"
  | "pending"
  | "in-review"
  | "draft"
  | "action-needed"
  | "success"
  | "warning"
  | "danger"
  | "info"
  | "neutral"
  | "purple"
  | "teal";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant | string;
  showDot?: boolean;
  size?: "sm" | "md";
  children: React.ReactNode;
}

export const Badge: React.FC<BadgeProps> = ({
  variant = "neutral",
  showDot = true,
  size = "md",
  className = "",
  children,
  ...props
}) => {
  // Normalize string variant if passed e.g. "Approved", "In Review", "Draft"
  const normalizedVariant = (
    typeof variant === "string" ? variant.toLowerCase().replace(/\s+/g, "-") : "neutral"
  ) as BadgeVariant;

  const getVariantStyles = (v: string) => {
    switch (v) {
      case "approved":
      case "success":
      case "online":
        return {
          container: "bg-emerald-50 text-emerald-700 border-emerald-200",
          dot: "bg-emerald-500",
        };
      case "pending":
      case "warning":
        return {
          container: "bg-amber-50 text-amber-700 border-amber-200",
          dot: "bg-amber-500",
        };
      case "in-review":
      case "info":
        return {
          container: "bg-sky-50 text-sky-700 border-sky-200",
          dot: "bg-sky-500",
        };
      case "action-needed":
      case "danger":
        return {
          container: "bg-rose-50 text-rose-700 border-rose-200",
          dot: "bg-rose-500",
        };
      case "teal":
      case "connected":
      case "healthy":
        return {
          container: "bg-teal-50 text-teal-700 border-teal-200",
          dot: "bg-teal-500",
        };
      case "purple":
        return {
          container: "bg-[#F5F3FF] text-[#6D4FD3] border-[#E9E2FB]",
          dot: "bg-[#6D4FD3]",
        };
      case "draft":
      case "neutral":
      default:
        return {
          container: "bg-slate-100 text-slate-700 border-slate-200",
          dot: "bg-slate-400",
        };
    }
  };

  const styles = getVariantStyles(normalizedVariant);
  const sizeStyles =
    size === "sm" ? "px-2 py-0.5 text-[11px] gap-1.5" : "px-2.5 py-1 text-xs gap-1.5";

  return (
    <span
      className={`inline-flex items-center font-medium rounded-full border transition-colors ${sizeStyles} ${styles.container} ${className}`}
      {...props}
    >
      {showDot && (
        <span
          className={`h-1.5 w-1.5 rounded-full shrink-0 ${styles.dot}`}
          aria-hidden="true"
        />
      )}
      <span>{children}</span>
    </span>
  );
};
