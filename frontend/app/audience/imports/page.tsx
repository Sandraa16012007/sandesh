"use client";

import React from "react";
import { AuthGate } from "@/components/auth/AuthGate";
import { ImportHistoryView } from "@/features/audience/components/import-history-view";

export default function AudienceImportHistoryPage() {
  return (
    <AuthGate permission="audience.view">
      <ImportHistoryView />
    </AuthGate>
  );
}
