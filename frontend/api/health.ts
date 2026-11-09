import { apiClient } from "./client";
import { AxiosError } from "axios";

export interface HealthResponse {
  status: "ok" | "error";
  database: "ok" | "error";
  redis: "ok" | "error";
  version: string;
  errors?: Record<string, unknown>;
}

const ERROR_RESPONSE: HealthResponse = {
  status: "error",
  database: "error",
  redis: "error",
  version: "unknown",
};

export async function fetchHealthStatus(): Promise<HealthResponse> {
  try {
    const response = await apiClient.get<HealthResponse>("/health/");
    return response.data;
  } catch (err) {
    const axiosErr = err as AxiosError<HealthResponse>;
    // 503 returns a body with error details — still parse it
    if (axiosErr.response?.data) {
      return axiosErr.response.data;
    }
    return ERROR_RESPONSE;
  }
}
