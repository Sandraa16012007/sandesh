"use client";

import { apiClient } from "./client";
import {
  CreateTemplatePayload,
  MessageTemplate,
  PaginatedTemplate,
  TemplateParams,
  TemplatePreviewResponse,
  UpdateTemplatePayload,
} from "@/types/templates";

export async function listTemplatesApi(
  params: TemplateParams = {}
): Promise<PaginatedTemplate> {
  const response = await apiClient.get<PaginatedTemplate>("/templates", {
    params,
  });
  return response.data;
}

export async function getTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.get<MessageTemplate>(`/templates/${id}`);
  return response.data;
}

export async function createTemplateApi(
  payload: CreateTemplatePayload
): Promise<MessageTemplate> {
  const response = await apiClient.post<MessageTemplate>("/templates", payload);
  return response.data;
}

export async function updateTemplateApi(
  id: number | string,
  payload: UpdateTemplatePayload
): Promise<MessageTemplate> {
  const response = await apiClient.patch<MessageTemplate>(
    `/templates/${id}`,
    payload
  );
  return response.data;
}

export async function deleteTemplateApi(id: number | string): Promise<void> {
  await apiClient.delete(`/templates/${id}`);
}

export async function duplicateTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.post<MessageTemplate>(
    `/templates/${id}/duplicate`,
    {}
  );
  return response.data;
}

export async function activateTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.post<MessageTemplate>(
    `/templates/${id}/activate`,
    {}
  );
  return response.data;
}

export async function deactivateTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.post<MessageTemplate>(
    `/templates/${id}/deactivate`,
    {}
  );
  return response.data;
}

export async function previewTemplateApi(
  id: number | string,
  payload: {
    recipient_id?: number | null;
    campaign_id?: number | null;
    subject?: string;
    content?: string;
  } = {}
): Promise<TemplatePreviewResponse> {
  const response = await apiClient.post<TemplatePreviewResponse>(
    `/templates/${id}/preview`,
    payload
  );
  return response.data;
}

export async function previewCampaignTemplateApi(
  campaignId: number | string,
  payload: {
    template_id: number;
    recipient_id?: number | null;
  }
): Promise<TemplatePreviewResponse> {
  const response = await apiClient.post<TemplatePreviewResponse>(
    `/campaigns/${campaignId}/preview`,
    payload
  );
  return response.data;
}

