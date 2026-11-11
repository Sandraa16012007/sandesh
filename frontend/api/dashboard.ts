import { apiClient } from "./client";
import type { DashboardSummaryResponse } from "@/types/dashboard";

/**
 * GET /api/v1/dashboard/summary
 * Live KPIs, breakdowns and pending items. Requires dashboard.view (all roles).
 * `awaiting_approval` is only included for users with users.manage.
 */
export async function fetchDashboardSummaryApi(): Promise<DashboardSummaryResponse> {
  const response = await apiClient.get<DashboardSummaryResponse>(
    "/dashboard/summary"
  );
  return response.data;
}
