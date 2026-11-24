"use client";

import { apiClient } from "./client";
import {
  Campaign,
  CampaignLinkedTemplate,
  CampaignParams,
  CampaignStatusLog,
  CreateCampaignPayload,
  PaginatedCampaign,
  UpdateCampaignPayload,
  CampaignTemplateLinkPayload,
  GenerateCampaignContentPayload,
  GenerateCampaignContentResponse,
} from "@/types/campaigns";

export async function listCampaignsApi(
  params: CampaignParams = {}
): Promise<PaginatedCampaign> {
  const response = await apiClient.get<PaginatedCampaign>("/campaigns", {
    params,
  });
  return response.data;
}

export async function getCampaignApi(
  id: number | string
): Promise<Campaign> {
  const response = await apiClient.get<Campaign>(`/campaigns/${id}`);
  return response.data;
}

export async function createCampaignApi(
  payload: CreateCampaignPayload
): Promise<Campaign> {
  const response = await apiClient.post<Campaign>("/campaigns", payload);
  return response.data;
}

export async function updateCampaignApi(
  id: number | string,
  payload: UpdateCampaignPayload
): Promise<Campaign> {
  const response = await apiClient.patch<Campaign>(
    `/campaigns/${id}`,
    payload
  );
  return response.data;
}

export async function deleteCampaignApi(id: number | string): Promise<void> {
  await apiClient.delete(`/campaigns/${id}`);
}

export async function submitCampaignApi(
  id: number | string
): Promise<Campaign> {
  const response = await apiClient.post<Campaign>(
    `/campaigns/${id}/submit`,
    {}
  );
  return response.data;
}

export async function approveCampaignApi(
  id: number | string
): Promise<Campaign> {
  const response = await apiClient.post<Campaign>(
    `/campaigns/${id}/approve`,
    {}
  );
  return response.data;
}

export async function rejectCampaignApi(
  id: number | string,
  reason: string
): Promise<Campaign> {
  const response = await apiClient.post<Campaign>(
    `/campaigns/${id}/reject`,
    { reason }
  );
  return response.data;
}

export async function revertCampaignApi(
  id: number | string,
  reason: string
): Promise<Campaign> {
  const response = await apiClient.post<Campaign>(
    `/campaigns/${id}/revert-to-draft`,
    { reason }
  );
  return response.data;
}

export async function cancelCampaignApi(
  id: number | string,
  reason: string
): Promise<Campaign> {
  const response = await apiClient.post<Campaign>(
    `/campaigns/${id}/cancel`,
    { reason }
  );
  return response.data;
}

export async function listCampaignHistoryApi(
  id: number | string,
  params: { page?: number; page_size?: number } = {}
): Promise<{ count: number; next: string | null; previous: string | null; results: CampaignStatusLog[] }> {
  const response = await apiClient.get<{
    count: number;
    next: string | null;
    previous: string | null;
    results: CampaignStatusLog[];
  }>(`/campaigns/${id}/history`, {
    params,
  });
  return response.data;
}

export async function listCampaignTemplatesApi(
  id: number | string
): Promise<CampaignLinkedTemplate[]> {
  const response = await apiClient.get<CampaignLinkedTemplate[]>(`/campaigns/${id}/templates`);
  return response.data;
}

export async function linkCampaignTemplateApi(
  id: number | string,
  payload: CampaignTemplateLinkPayload
): Promise<Partial<CampaignLinkedTemplate>> {
  const response = await apiClient.post<Partial<CampaignLinkedTemplate>>(
    `/campaigns/${id}/templates`,
    payload
  );
  return response.data;
}

export async function setDefaultCampaignTemplateApi(
  id: number | string,
  template_id: number | string,
  is_default: boolean
): Promise<Partial<CampaignLinkedTemplate>> {
  const response = await apiClient.patch<Partial<CampaignLinkedTemplate>>(
    `/campaigns/${id}/templates/${template_id}`,
    { is_default }
  );
  return response.data;
}

export async function unlinkCampaignTemplateApi(
  id: number | string,
  template_id: number | string
): Promise<void> {
  await apiClient.delete(`/campaigns/${id}/templates/${template_id}`);
}

export async function generateCampaignContentApi(
  id: number | string,
  payload: GenerateCampaignContentPayload = {}
): Promise<GenerateCampaignContentResponse> {
  const response = await apiClient.post<GenerateCampaignContentResponse>(
    `/campaigns/${id}/generate`,
    payload
  );
  return response.data;
}


