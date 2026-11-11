"use client";

import React from "react";
import { Badge } from "@/components/ui/badge";

export function AudienceStatusBadge({ isActive }: { isActive: boolean }) {
  return (
    <Badge variant={isActive ? "success" : "neutral"} size="sm">
      {isActive ? "Active" : "Inactive"}
    </Badge>
  );
}

export function OptOutBadge({ isUnsubscribed }: { isUnsubscribed: boolean }) {
  if (!isUnsubscribed) return null;
  return (
    <Badge variant="danger" size="sm">
      Opted out
    </Badge>
  );
}

export function ConsentBadge({ consentGiven }: { consentGiven: boolean }) {
  return (
    <Badge variant={consentGiven ? "success" : "warning"} size="sm">
      {consentGiven ? "Consent given" : "No consent"}
    </Badge>
  );
}
