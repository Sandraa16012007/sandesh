import { AxiosError } from "axios";
import type { ApiErrorResponse } from "@/types/auth";

export interface ParsedApiError {
  code: string;
  message: string;
  details: Record<string, string[]>;
  status?: number;
}

const DEFAULT_MESSAGE =
  "Unable to reach the SANDESH service. Check your connection and try again.";

function normalizeDetails(
  details: Record<string, string[] | string> | undefined
): Record<string, string[]> {
  if (!details) return {};
  return Object.entries(details).reduce<Record<string, string[]>>(
    (acc, [key, value]) => {
      if (Array.isArray(value)) {
        acc[key] = value.map(String);
      } else if (value !== null && value !== undefined) {
        acc[key] = [String(value)];
      }
      return acc;
    },
    {}
  );
}

/**
 * Converts any thrown error into the standardized SANDESH error envelope.
 * Backend contract: `{ error: { code, message, details } }`.
 */
export function parseApiError(error: unknown): ParsedApiError {
  const axiosError = error as AxiosError<ApiErrorResponse>;
  const response = axiosError?.response;
  const status = response?.status;
  const envelope = response?.data?.error;

  if (envelope) {
    return {
      code: envelope.code || "error",
      message: envelope.message || "The request could not be completed.",
      details: normalizeDetails(envelope.details),
      status,
    };
  }

  if (status === 403) {
    return {
      code: "permission_denied",
      message:
        "You do not have permission to perform this action. Contact an administrator if you believe you need access.",
      details: {},
      status,
    };
  }

  if (status === 404) {
    return {
      code: "not_found",
      message: "The requested record could not be found.",
      details: {},
      status,
    };
  }

  if (status && status >= 500) {
    return {
      code: "server_error",
      message: "The server could not complete the request. Please try again.",
      details: {},
      status,
    };
  }

  if (axiosError?.code === "ECONNABORTED" || axiosError?.code === "ETIMEDOUT") {
    return {
      code: "timeout",
      message: "The request timed out. Please try again.",
      details: {},
      status,
    };
  }

  return {
    code: "network_error",
    message: DEFAULT_MESSAGE,
    details: {},
    status,
  };
}

/** Reads the first field-level validation message from a parsed error. */
export function getFieldError(
  error: ParsedApiError | null | undefined,
  field: string
): string | null {
  const messages = error?.details?.[field];
  if (!messages || messages.length === 0) return null;
  return messages[0];
}
