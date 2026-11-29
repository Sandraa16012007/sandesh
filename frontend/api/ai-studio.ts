import type { AxiosRequestConfig } from "axios";
import { isAxiosError } from "axios";
import { createApi, type BaseQueryFn } from "@reduxjs/toolkit/query/react";

import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import { AI_GENERATION_TIMEOUT_MS } from "@/lib/api-timeouts";
import type { Campaign, CampaignParams, PaginatedCampaign } from "@/types/campaigns";
import type { DraftPage, DraftRevision, GeneratedDraft, StudioGenerationOptions } from "@/types/ai-studio";

export interface StudioApiError extends ParsedApiError {
  retryAfter?: number;
}

const axiosQuery: BaseQueryFn<AxiosRequestConfig, unknown, StudioApiError> = async (config, { signal }) => {
  try {
    const { apiClient } = await import("./client");
    const response = await apiClient.request({ ...config, signal });
    return { data: response.data };
  } catch (error) {
    const parsed = parseApiError(error);
    const retryAfter = isAxiosError(error) ? Number(error.response?.headers["retry-after"]) : NaN;
    return {
      error: {
        ...parsed,
        ...(parsed.status === 429 ? { retryAfter: Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : 60 } : {}),
      },
    };
  }
};

interface DraftRef {
  campaignId: number;
  draftId: number;
}

interface DraftWrite {
  campaignId: number;
  idempotencyKey: string;
}

const draftCollection = (campaignId: number) => `/campaigns/${campaignId}/generated-content`;
const draftUrl = ({ campaignId, draftId }: DraftRef) => `${draftCollection(campaignId)}/${draftId}`;
const draftHistoryTag = (id: number) => ({ type: "DraftHistory" as const, id });
const writeHeaders = (idempotencyKey: string) => ({ "Idempotency-Key": idempotencyKey });

export const aiStudioApi = createApi({
  reducerPath: "aiStudioApi",
  baseQuery: axiosQuery,
  tagTypes: ["DraftHistory"],
  endpoints: (build) => ({
    studioCampaigns: build.query<PaginatedCampaign, CampaignParams>({
      query: (params) => ({ url: "/campaigns", params }),
    }),
    studioCampaign: build.query<Campaign, number>({
      query: (id) => ({ url: `/campaigns/${id}` }),
    }),
    draftHistory: build.infiniteQuery<DraftPage, number, number>({
      infiniteQueryOptions: {
        initialPageParam: 1,
        getNextPageParam: (lastPage, _pages, page) => lastPage.next ? page + 1 : undefined,
      },
      query: ({ queryArg, pageParam }) => ({ url: draftCollection(queryArg), params: { page: pageParam } }),
      providesTags: (_result, _error, id) => [draftHistoryTag(id)],
    }),
    generateDraft: build.mutation<GeneratedDraft, DraftWrite & {
      options: StudioGenerationOptions & { action_type?: "shorten" | "expand" };
    }>({
      query: ({ campaignId, idempotencyKey, options }) => ({
        url: `/campaigns/${campaignId}/generate`,
        method: "POST",
        timeout: AI_GENERATION_TIMEOUT_MS,
        data: options,
        headers: writeHeaders(idempotencyKey),
      }),
      invalidatesTags: (result, _error, { campaignId }) => result ? [draftHistoryTag(campaignId)] : [],
    }),
    regenerateDraft: build.mutation<GeneratedDraft, DraftRef & DraftWrite & { options: StudioGenerationOptions }>({
      query: ({ idempotencyKey, options, ...draft }) => ({
        url: `${draftUrl(draft)}/regenerate`,
        method: "POST",
        timeout: AI_GENERATION_TIMEOUT_MS,
        data: options,
        headers: writeHeaders(idempotencyKey),
      }),
      invalidatesTags: (result, error, { campaignId }) => result || error?.status === 409 ? [draftHistoryTag(campaignId)] : [],
    }),
    reviseDraft: build.mutation<GeneratedDraft, DraftRef & DraftWrite & { revision: DraftRevision }>({
      query: ({ idempotencyKey, revision, ...draft }) => ({
        url: draftUrl(draft),
        method: "PATCH",
        data: revision,
        headers: writeHeaders(idempotencyKey),
      }),
      invalidatesTags: (result, error, { campaignId }) => result || error?.status === 409 ? [draftHistoryTag(campaignId)] : [],
    }),
  }),
});

export const {
  useStudioCampaignsQuery,
  useStudioCampaignQuery,
  useDraftHistoryInfiniteQuery,
  useGenerateDraftMutation,
  useRegenerateDraftMutation,
  useReviseDraftMutation,
} = aiStudioApi;
