"use client";

import React from "react";
import { Badge } from "@/components/ui/badge";
import type { ImportJobStatus } from "@/types/audience";

const STATUS_META: Record<
  ImportJobStatus,
  { label: string; variant: "info" | "purple" | "success" | "warning" | "danger" }
> = {
  QUEUED: { label: "Queued", variant: "info" },
  PROCESSING: { label: "Processing", variant: "purple" },
  COMPLETED: { label: "Completed", variant: "success" },
  COMPLETED_WITH_ERRORS: { label: "Completed with errors", variant: "warning" },
  FAILED: { label: "Failed", variant: "danger" },
};

export function ImportStatusBadge({ status }: { status: ImportJobStatus }) {
  const meta = STATUS_META[status] ?? { label: status, variant: "neutral" as const };
  return (
    <Badge variant={meta.variant} size="sm">
      {meta.label}
    </Badge>
  );
}
