import { apiClient } from "./client";
import type { DashboardEngagementTotals, DashboardSummaryResponse } from "@/types/dashboard";

/**
 * GET /api/v1/dashboard/summary/
 * Live KPIs, breakdowns and pending items. Requires dashboard.view (all roles).
 * `awaiting_approval` is only included for users with users.manage.
 */
export async function fetchDashboardSummaryApi(): Promise<DashboardSummaryResponse> {
  const response = await apiClient.get<DashboardSummaryResponse>(
    "/dashboard/summary/"
  );
  return response.data;
}

export async function fetchDashboardEngagementApi(signal: AbortSignal): Promise<DashboardEngagementTotals> {
  const start = new Date();
  const end = new Date(start);
  start.setUTCDate(start.getUTCDate() - 29);
  end.setUTCDate(end.getUTCDate() + 1);
  const response = await apiClient.get<{ totals: DashboardEngagementTotals }>("/analytics", {
    signal,
    params: { start_date: start.toISOString().slice(0, 10), end_date: end.toISOString().slice(0, 10) },
  });
  return response.data.totals;
}
