import { apiClient } from "./client";
import type {
  CreateSegmentPayload,
  PaginatedSegment,
  Segment,
  SegmentParams,
  SegmentPreview,
  SegmentRules,
  UpdateSegmentPayload,
} from "@/types/segments";
import type { PaginatedAudience } from "@/types/audience";

/** GET /api/v1/segments — paginated list (filters: is_active, search) */
export async function listSegmentsApi(
  params: SegmentParams = {}
): Promise<PaginatedSegment> {
  const response = await apiClient.get<PaginatedSegment>("/segments", {
    params,
  });
  return response.data;
}

/** GET /api/v1/segments/{id} — detail with rules_summary */
export async function getSegmentApi(id: number | string): Promise<Segment> {
  const response = await apiClient.get<Segment>(`/segments/${id}`);
  return response.data;
}

/** POST /api/v1/segments — create (response includes fresh last_count) */
export async function createSegmentApi(
  payload: CreateSegmentPayload
): Promise<Segment> {
  const response = await apiClient.post<Segment>("/segments", payload);
  return response.data;
}

/** PATCH /api/v1/segments/{id} — update (also used to archive/restore) */
export async function updateSegmentApi(
  id: number | string,
  payload: UpdateSegmentPayload
): Promise<Segment> {
  const response = await apiClient.patch<Segment>(`/segments/${id}`, payload);
  return response.data;
}

/** DELETE /api/v1/segments/{id} — 409 in_use if referenced by a campaign */
export async function deleteSegmentApi(id: number | string): Promise<void> {
  await apiClient.delete(`/segments/${id}`);
}

/** POST /api/v1/segments/{id}/duplicate — "Copy of ..." */
export async function duplicateSegmentApi(
  id: number | string
): Promise<Segment> {
  const response = await apiClient.post<Segment>(
    `/segments/${id}/duplicate`
  );
  return response.data;
}

/** POST /api/v1/segments/{id}/recount — recompute and cache last_count */
export async function recountSegmentApi(id: number | string): Promise<Segment> {
  const response = await apiClient.post<Segment>(`/segments/${id}/recount`);
  return response.data;
}

/** POST /api/v1/segments/preview — count + breakdowns without saving */
export async function previewSegmentApi(
  rules: SegmentRules
): Promise<SegmentPreview> {
  const response = await apiClient.post<SegmentPreview>("/segments/preview", {
    rules,
  });
  return response.data;
}

/** GET /api/v1/segments/{id}/members — paginated sample (masking applies) */
export async function listSegmentMembersApi(
  id: number | string,
  params: { page?: number; page_size?: number } = {}
): Promise<PaginatedAudience> {
  const response = await apiClient.get<PaginatedAudience>(
    `/segments/${id}/members`,
    { params }
  );
  return response.data;
}
