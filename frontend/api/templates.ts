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

type TemplateResponse = Omit<MessageTemplate, "language"> & { language: number | string; language_code?: string };

function withLanguageCode(template: TemplateResponse): MessageTemplate {
  return { ...template, language: template.language_code ?? String(template.language) };
}

export async function listTemplatesApi(
  params: TemplateParams = {}
): Promise<PaginatedTemplate> {
  const response = await apiClient.get<Omit<PaginatedTemplate, "results"> & { results: TemplateResponse[] }>("/templates", {
    params,
  });
  return { ...response.data, results: response.data.results.map(withLanguageCode) };
}

export async function getTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.get<TemplateResponse>(`/templates/${id}`);
  return withLanguageCode(response.data);
}

export async function createTemplateApi(
  payload: CreateTemplatePayload
): Promise<MessageTemplate> {
  const response = await apiClient.post<TemplateResponse>("/templates", payload);
  return withLanguageCode(response.data);
}

export async function updateTemplateApi(
  id: number | string,
  payload: UpdateTemplatePayload
): Promise<MessageTemplate> {
  const response = await apiClient.patch<TemplateResponse>(
    `/templates/${id}`,
    payload
  );
  return withLanguageCode(response.data);
}

export async function deleteTemplateApi(id: number | string): Promise<void> {
  await apiClient.delete(`/templates/${id}`);
}

export async function duplicateTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.post<TemplateResponse>(
    `/templates/${id}/duplicate`,
    {}
  );
  return withLanguageCode(response.data);
}

export async function activateTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.post<TemplateResponse>(
    `/templates/${id}/activate`,
    {}
  );
  return withLanguageCode(response.data);
}

export async function deactivateTemplateApi(
  id: number | string
): Promise<MessageTemplate> {
  const response = await apiClient.post<TemplateResponse>(
    `/templates/${id}/deactivate`,
    {}
  );
  return withLanguageCode(response.data);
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
    language?: string;
    recipient_id?: number | null;
  }
): Promise<TemplatePreviewResponse> {
  const response = await apiClient.post<TemplatePreviewResponse>(
    `/campaigns/${campaignId}/preview`,
    payload
  );
  return response.data;
}

