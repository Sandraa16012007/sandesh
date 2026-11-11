"use client";

import React from "react";
import { AuthGate } from "@/components/auth/AuthGate";
import { AudienceView } from "@/features/audience/components/audience-view";

export default function AudiencePage() {
  return (
    <AuthGate permission="audience.view">
      <AudienceView />
    </AuthGate>
  );
}
