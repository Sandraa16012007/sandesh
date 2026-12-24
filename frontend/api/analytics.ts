import { apiClient } from "./client";
import type { AnalyticsQueryParams, CampaignAnalyticsResponse } from "@/types/analytics";

export async function fetchCampaignAnalyticsApi(
  params: AnalyticsQueryParams = {},
  signal?: AbortSignal
): Promise<CampaignAnalyticsResponse> {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== "")
  );
  const response = await apiClient.get<CampaignAnalyticsResponse>("/analytics", {
    params: cleanParams,
    signal,
  });
  return response.data;
}
