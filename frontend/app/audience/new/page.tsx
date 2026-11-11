"use client";

import React from "react";
import { AuthGate } from "@/components/auth/AuthGate";
import { AudienceForm } from "@/features/audience/components/audience-form";

export default function NewAudiencePage() {
  return (
    <AuthGate permission="audience.write">
      <AudienceForm mode="create" />
    </AuthGate>
  );
}
