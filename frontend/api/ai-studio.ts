import type { AxiosRequestConfig } from "axios";
import { isAxiosError } from "axios";
import { createApi, type BaseQueryFn } from "@reduxjs/toolkit/query/react";

import { parseApiError, type ParsedApiError } from "@/lib/api-error";
import { AI_GENERATION_TIMEOUT_MS } from "@/lib/api-timeouts";
import type { Campaign, CampaignParams, PaginatedCampaign } from "@/types/campaigns";
import type {
  CampaignTranslation, ContentAnalysis, DraftPage, DraftRevision, GeneratedDraft, OptimizationOptions,
  OptimizationPage, OptimizedDraft, PersonalizationPage, PersonalizedDraft, StudioGenerationOptions,
  TranslationJob, TranslationLanguage, TranslationPage, TranslationReview, TranslationRevision,
} from "@/types/ai-studio";
import type { PaginatedSegment, SegmentParams } from "@/types/segments";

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
const translationHistoryTag = (id: number) => ({ type: "TranslationHistory" as const, id });
const personalizationTag = (id: number) => ({ type: "Personalizations" as const, id });
const optimizationTag = (id: number) => ({ type: "Optimizations" as const, id });
const translationUrl = (source: DraftRef) => `${draftUrl(source)}/translations`;
const writeHeaders = (idempotencyKey: string) => ({ "Idempotency-Key": idempotencyKey });

export const aiStudioApi = createApi({
  reducerPath: "aiStudioApi",
  baseQuery: axiosQuery,
  tagTypes: ["DraftHistory", "TranslationHistory", "Personalizations", "Optimizations"],
  endpoints: (build) => ({
    studioCampaigns: build.query<PaginatedCampaign, CampaignParams>({
      query: (params) => ({ url: "/campaigns", params }),
    }),
    studioCampaign: build.query<Campaign, number>({
      query: (id) => ({ url: `/campaigns/${id}` }),
    }),
    studioSegments: build.query<PaginatedSegment, SegmentParams>({
      query: (params) => ({ url: "/segments", params: { ...params, is_active: true } }),
    }),
    studioDraft: build.query<GeneratedDraft, DraftRef>({
      query: (ref) => ({ url: draftUrl(ref) }),
      providesTags: (_result, _error, { campaignId }) => [draftHistoryTag(campaignId)],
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
      invalidatesTags: (result, error, { campaignId }) => result || error?.status === 409
        ? [draftHistoryTag(campaignId), translationHistoryTag(campaignId)] : [],
    }),
    reviseDraft: build.mutation<GeneratedDraft, DraftRef & DraftWrite & { revision: DraftRevision }>({
      query: ({ idempotencyKey, revision, ...draft }) => ({
        url: draftUrl(draft),
        method: "PATCH",
        data: revision,
        headers: writeHeaders(idempotencyKey),
      }),
      invalidatesTags: (result, error, { campaignId }) => result || error?.status === 409
        ? [draftHistoryTag(campaignId), translationHistoryTag(campaignId)] : [],
    }),
    translationHistory: build.infiniteQuery<TranslationPage, DraftRef, number>({
      infiniteQueryOptions: {
        initialPageParam: 1,
        getNextPageParam: (lastPage, _pages, page) => lastPage.next ? page + 1 : undefined,
      },
      query: ({ queryArg, pageParam }) => ({ url: translationUrl(queryArg), params: { page: pageParam } }),
      providesTags: (_result, _error, { campaignId }) => [translationHistoryTag(campaignId)],
    }),
    translationJob: build.query<{ job: TranslationJob | null }, DraftRef & { jobId?: number }>({
      query: ({ jobId, ...source }) => ({ url: `${translationUrl(source)}/jobs${jobId ? `/${jobId}` : ""}` }),
    }),
    translateDraft: build.mutation<TranslationJob, DraftRef & { targets: TranslationLanguage[]; retryFailed?: boolean }>({
      query: ({ targets, retryFailed, ...source }) => ({
        url: translationUrl(source), method: "POST",
        data: { target_languages: targets, ...(retryFailed && { retry_failed: true }) },
      }),
      invalidatesTags: (result, error, { campaignId }) => result || error?.status === 409 || !error?.status || error.status >= 500
        ? [translationHistoryTag(campaignId), ...(error?.status === 409 ? [draftHistoryTag(campaignId)] : [])] : [],
      async onQueryStarted({ campaignId, draftId }, { dispatch, queryFulfilled }) {
        try {
          const { data: job } = await queryFulfilled;
          await dispatch(aiStudioApi.util.upsertQueryData("translationJob", { campaignId, draftId, jobId: job.id }, { job }));
        } catch {
          // A failed submission is handled by the workspace.
        }
      },
    }),
    reviseTranslation: build.mutation<CampaignTranslation, DraftRef & { translationId: number; revision: TranslationRevision }>({
      query: ({ translationId, revision, ...source }) => ({
        url: `${translationUrl(source)}/${translationId}/revisions`, method: "POST", data: revision,
      }),
      invalidatesTags: (result, error, { campaignId }) => result || error?.status === 409 || !error?.status
        ? [translationHistoryTag(campaignId), ...(error?.status === 409 ? [draftHistoryTag(campaignId)] : [])] : [],
    }),
    reviewTranslation: build.mutation<CampaignTranslation, DraftRef & { translationId: number; review: TranslationReview }>({
      query: ({ translationId, review, ...source }) => ({
        url: `${translationUrl(source)}/${translationId}`, method: "PATCH", data: review,
      }),
      invalidatesTags: (result, error, { campaignId }) => result || error?.status === 409 || !error?.status
        ? [translationHistoryTag(campaignId), ...(error?.status === 409 ? [draftHistoryTag(campaignId)] : [])] : [],
    }),
    personalizationHistory: build.infiniteQuery<PersonalizationPage, DraftRef, number>({
      infiniteQueryOptions: {
        initialPageParam: 1,
        getNextPageParam: (lastPage, _pages, page) => lastPage.next ? page + 1 : undefined,
      },
      query: ({ queryArg, pageParam }) => ({ url: `${draftUrl(queryArg)}/personalizations`, params: { page: pageParam } }),
      providesTags: (_result, _error, { draftId }) => [personalizationTag(draftId)],
    }),
    personalizeDraft: build.mutation<{ results: PersonalizedDraft[] }, DraftRef & { segmentIds: number[] }>({
      query: ({ segmentIds, ...ref }) => ({
        url: `${draftUrl(ref)}/personalizations`, method: "POST", data: { segment_ids: segmentIds },
        timeout: AI_GENERATION_TIMEOUT_MS,
      }),
      invalidatesTags: (result, error, { campaignId, draftId }) => result || error?.status === 409 || !error?.status
        ? [personalizationTag(draftId), draftHistoryTag(campaignId)] : [],
    }),
    analyzeCopy: build.query<ContentAnalysis, DraftRef>({
      query: (ref) => ({ url: `${draftUrl(ref)}/sentiment`, method: "POST", data: {}, timeout: AI_GENERATION_TIMEOUT_MS }),
    }),
    optimizationHistory: build.infiniteQuery<OptimizationPage, DraftRef, number>({
      infiniteQueryOptions: {
        initialPageParam: 1,
        getNextPageParam: (lastPage, _pages, page) => lastPage.next ? page + 1 : undefined,
      },
      query: ({ queryArg, pageParam }) => ({ url: `${draftUrl(queryArg)}/optimizations`, params: { page: pageParam } }),
      providesTags: (_result, _error, { draftId }) => [optimizationTag(draftId)],
    }),
    optimizeCopy: build.mutation<OptimizedDraft, DraftRef & DraftWrite & { options: OptimizationOptions }>({
      query: ({ idempotencyKey, options, ...ref }) => ({
        url: `${draftUrl(ref)}/optimizations`, method: "POST", data: options,
        timeout: AI_GENERATION_TIMEOUT_MS, headers: writeHeaders(idempotencyKey),
      }),
      invalidatesTags: (result, error, { campaignId, draftId }) => result || error?.status === 409 || !error?.status
        ? [optimizationTag(draftId), draftHistoryTag(campaignId)] : [],
    }),
  }),
});

export const {
  useStudioCampaignsQuery,
  useStudioCampaignQuery,
  useStudioDraftQuery,
  useDraftHistoryInfiniteQuery,
  useGenerateDraftMutation,
  useRegenerateDraftMutation,
  useReviseDraftMutation,
  useTranslationHistoryInfiniteQuery,
  useTranslateDraftMutation,
  useReviseTranslationMutation,
  useReviewTranslationMutation,
  useStudioSegmentsQuery,
  usePersonalizationHistoryInfiniteQuery,
  usePersonalizeDraftMutation,
  useLazyAnalyzeCopyQuery,
  useOptimizationHistoryInfiniteQuery,
  useOptimizeCopyMutation,
} = aiStudioApi;
