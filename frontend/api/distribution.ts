import { isAxiosError } from "axios";
import { apiClient } from "./client";
import type { Campaign } from "@/types/campaigns";
import type {
  DeliveryContent, DeliveryFilters, DistributionChannel, DistributionDelivery, DistributionPage, DistributionRun,
  DistributionRunDetail, DistributionSchedule, EngagementSummary, ProbeResult, ReachEstimate, Readiness, SchedulePayload,
} from "@/types/distribution";

export async function getReadiness(id: number, signal?: AbortSignal) {
  return (await apiClient.get<Readiness>(`/campaigns/${id}/provider-readiness`, { signal })).data;
}

export async function estimateReach(id: number, channels: DistributionChannel[], signal?: AbortSignal, fallbackToEnglish = false) {
  return (await apiClient.post<ReachEstimate>(`/campaigns/${id}/reach-estimate`, {
    channels, fallback_to_english: fallbackToEnglish,
  }, { signal })).data;
}

export async function submitSchedule(id: number, payload: SchedulePayload, key: string) {
  return (await apiClient.post<DistributionSchedule>(`/campaigns/${id}/schedule`, payload, {
    headers: { "Idempotency-Key": key },
  })).data;
}

export async function listRuns(id: number, page: number, signal?: AbortSignal) {
  return (await apiClient.get<DistributionPage<DistributionRun>>(`/campaigns/${id}/runs`, { params: { page }, signal })).data;
}

export async function getRun(id: number, runId: number, signal?: AbortSignal) {
  return (await apiClient.get<DistributionRunDetail>(`/campaigns/${id}/runs/${runId}`, { signal })).data;
}

export async function getDeliveryContent(id: number, runId: number, messageId: number, signal?: AbortSignal) {
  return (await apiClient.get<DeliveryContent>(`/campaigns/${id}/runs/${runId}/deliveries/${messageId}/content`, { signal })).data;
}

export async function getEngagement(id: number, runId: number | null, signal?: AbortSignal) {
  const path = runId === null ? `/campaigns/${id}` : `/campaigns/${id}/runs/${runId}`;
  return (await apiClient.get<EngagementSummary>(`${path}/engagement`, { signal })).data;
}

export async function getMockEngagementLink(id: number, runId: number, messageId: number) {
  return (await apiClient.get<{ url: string }>(`/campaigns/${id}/runs/${runId}/deliveries/${messageId}/mock-engagement-link`)).data;
}

export async function listDeliveries(id: number, runId: number, page: number, filters: DeliveryFilters, signal?: AbortSignal) {
  return (await apiClient.get<DistributionPage<DistributionDelivery>>(`/campaigns/${id}/runs/${runId}/deliveries`, {
    params: { ...filters, page }, signal,
  })).data;
}

export async function cancelSchedule(id: number, scheduleId: number) {
  return (await apiClient.post<DistributionSchedule>(`/campaigns/${id}/schedules/${scheduleId}/cancel`, {})).data;
}

export async function retryDelivery(id: number, runId: number, messageId: number) {
  return (await apiClient.post<DistributionDelivery>(`/campaigns/${id}/runs/${runId}/deliveries/${messageId}/retry`, {})).data;
}

export async function updateApprovedCopy(
  id: number,
  payload: { template_id: number; language: string; subject: string; body: string },
) {
  return (await apiClient.patch<Campaign>(`/campaigns/${id}/approved-copy`, payload)).data;
}

export async function testProvider(id: number, channel: DistributionChannel, destination: string, send: boolean) {
  try {
    return (await apiClient.post<ProbeResult>(`/campaigns/${id}/provider-test-send`, { channel, destination, send })).data;
  } catch (error) {
    if (isAxiosError<ProbeResult>(error) && error.response?.data?.result === "failed") return error.response.data;
    throw error;
  }
}
