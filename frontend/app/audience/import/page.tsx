"use client";

import React from "react";
import { AuthGate } from "@/components/auth/AuthGate";
import { ImportWizard } from "@/features/audience/components/import-wizard";

export default function AudienceImportPage() {
  return (
    <AuthGate permission="audience.import">
      <ImportWizard />
    </AuthGate>
  );
}
