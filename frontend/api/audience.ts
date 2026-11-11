import { apiClient } from "./client";
import type {
  AudienceMember,
  AudienceMemberParams,
  AudienceStats,
  CreateAudiencePayload,
  Department,
  District,
  ImportJob,
  ImportJobParams,
  Language,
  Occupation,
  PaginatedAudience,
  PaginatedImportJobs,
  PaginatedImportRowErrors,
  State,
  UpdateAudiencePayload,
  UploadImportPayload,
} from "@/types/audience";

/** GET /api/v1/audience — paginated list with server-side filters */
export async function listAudienceApi(
  params: AudienceMemberParams = {}
): Promise<PaginatedAudience> {
  const response = await apiClient.get<PaginatedAudience>("/audience", {
    params,
  });
  return response.data;
}

/** GET /api/v1/audience/{id} */
export async function getAudienceMemberApi(
  id: number | string
): Promise<AudienceMember> {
  const response = await apiClient.get<AudienceMember>(`/audience/${id}`);
  return response.data;
}

/** POST /api/v1/audience */
export async function createAudienceMemberApi(
  payload: CreateAudiencePayload
): Promise<AudienceMember> {
  const response = await apiClient.post<AudienceMember>("/audience", payload);
  return response.data;
}

/** PATCH /api/v1/audience/{id} */
export async function updateAudienceMemberApi(
  id: number | string,
  payload: UpdateAudiencePayload
): Promise<AudienceMember> {
  const response = await apiClient.patch<AudienceMember>(
    `/audience/${id}`,
    payload
  );
  return response.data;
}

/** DELETE /api/v1/audience/{id} */
export async function deleteAudienceMemberApi(
  id: number | string
): Promise<void> {
  await apiClient.delete(`/audience/${id}`);
}

/** POST /api/v1/audience/{id}/activate */
export async function activateAudienceMemberApi(
  id: number | string
): Promise<AudienceMember> {
  const response = await apiClient.post<AudienceMember>(
    `/audience/${id}/activate`
  );
  return response.data;
}

/** POST /api/v1/audience/{id}/deactivate */
export async function deactivateAudienceMemberApi(
  id: number | string
): Promise<AudienceMember> {
  const response = await apiClient.post<AudienceMember>(
    `/audience/${id}/deactivate`
  );
  return response.data;
}

/** POST /api/v1/audience/{id}/opt-out */
export async function optOutAudienceMemberApi(
  id: number | string
): Promise<AudienceMember> {
  const response = await apiClient.post<AudienceMember>(
    `/audience/${id}/opt-out`
  );
  return response.data;
}

/** GET /api/v1/audience/stats */
export async function getAudienceStatsApi(
  params: Pick<
    AudienceMemberParams,
    | "search"
    | "state"
    | "district"
    | "language"
    | "gender"
    | "occupation"
    | "department"
    | "age_min"
    | "age_max"
    | "is_active"
    | "consent_given"
    | "is_unsubscribed"
  > = {}
): Promise<AudienceStats> {
  const response = await apiClient.get<AudienceStats>("/audience/stats", {
    params,
  });
  return response.data;
}

/** GET /api/v1/audience/import/template — header-only CSV template */
export async function downloadAudienceImportTemplateApi(): Promise<Blob> {
  const response = await apiClient.get("/audience/import/template", {
    responseType: "blob",
    timeout: 30000,
  });
  return response.data as Blob;
}

/** POST /api/v1/audience/imports — multipart upload, returns the queued job */
export async function uploadAudienceImportApi(
  payload: UploadImportPayload
): Promise<ImportJob> {
  const form = new FormData();
  form.append("file", payload.file);
  form.append("consent_confirmed", String(payload.consent_confirmed));
  form.append("consent_source", payload.consent_source);

  const response = await apiClient.post<{ job: ImportJob }>(
    "/audience/imports",
    form,
    {
      headers: { "Content-Type": "multipart/form-data" },
      // Synchronous fallback mode can process large files inline.
      timeout: 120000,
    }
  );
  return response.data.job;
}

/** GET /api/v1/audience/imports — paginated import history */
export async function listAudienceImportJobsApi(
  params: ImportJobParams = {}
): Promise<PaginatedImportJobs> {
  const response = await apiClient.get<PaginatedImportJobs>("/audience/imports", {
    params,
  });
  return response.data;
}

/** GET /api/v1/audience/imports/{id} — status and progress */
export async function getAudienceImportJobApi(
  id: number | string
): Promise<ImportJob> {
  const response = await apiClient.get<ImportJob>(`/audience/imports/${id}`);
  return response.data;
}

/** GET /api/v1/audience/imports/{id}/errors — paginated row errors */
export async function listAudienceImportErrorsApi(
  id: number | string,
  params: { page?: number; page_size?: number } = {}
): Promise<PaginatedImportRowErrors> {
  const response = await apiClient.get<PaginatedImportRowErrors>(
    `/audience/imports/${id}/errors`,
    { params }
  );
  return response.data;
}

/** GET /api/v1/audience/imports/{id}/errors.csv — downloadable error report */
export async function downloadAudienceImportErrorsApi(
  id: number | string
): Promise<Blob> {
  const response = await apiClient.get("/audience/imports/" + id + "/errors.csv", {
    responseType: "blob",
    timeout: 30000,
  });
  return response.data as Blob;
}

/** GET /api/v1/meta/languages */
export async function listLanguagesApi(): Promise<Language[]> {
  const response = await apiClient.get<Language[]>("/meta/languages");
  return response.data;
}

/** GET /api/v1/meta/states */
export async function listStatesApi(): Promise<State[]> {
  const response = await apiClient.get<State[]>("/meta/states");
  return response.data;
}

/** GET /api/v1/meta/districts?state={stateId} */
export async function listDistrictsApi(
  stateId: number | string
): Promise<District[]> {
  const response = await apiClient.get<District[]>("/meta/districts", {
    params: { state: stateId },
  });
  return response.data;
}

/** GET /api/v1/meta/occupations */
export async function listOccupationsApi(): Promise<Occupation[]> {
  const response = await apiClient.get<Occupation[]>("/meta/occupations");
  return response.data;
}

/** GET /api/v1/departments */
export async function listDepartmentsApi(): Promise<Department[]> {
  const response = await apiClient.get<Department[]>("/departments");
  return response.data;
}
