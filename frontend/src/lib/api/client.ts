/**
 * @fileoverview HTTP client: base URL, timeout, JWT, fetchApi wrapper
 * @description Streaming POST /api/chat/{id}/messages uses separate fetch (no default timeout); see chatApi.sendMessage in endpoints
 */

import { parseFastApiErrorBody } from "../api-errors";

/** API base URL; defaults to local backend */
export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/**
 * Default request timeout (ms).
 * RAG/LLM cold start or vector search may exceed 30s; override with NEXT_PUBLIC_API_TIMEOUT_MS.
 */
function parseApiTimeoutMs(): number {
  const raw =
    typeof process.env.NEXT_PUBLIC_API_TIMEOUT_MS === "string"
      ? process.env.NEXT_PUBLIC_API_TIMEOUT_MS.trim()
      : "";
  if (raw && /^\d+$/.test(raw)) {
    const n = Number(raw);
    if (n >= 5_000 && n <= 3_600_000) return n;
  }
  return 120_000;
}

export const DEFAULT_TIMEOUT_MS = parseApiTimeoutMs();

/**
 * API error with HTTP status and readable message (from FastAPI detail)
 */
export class ApiError extends Error {
  public status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** fetchApi options (timeoutMs / data not passed to native fetch) */
export type FetchApiOptions = RequestInit & {
  data?: unknown;
  /** per-request timeout ms; default if omitted */
  timeoutMs?: number;
};

/**
 * Unified JSON API: Authorization, 401 clears token, 204, timeout abort
 */
export async function fetchApi<T = unknown>(
  url: string,
  options: FetchApiOptions = {},
): Promise<T> {
  const { data, timeoutMs, ...rest } = options;
  const effectiveTimeoutMs = timeoutMs ?? DEFAULT_TIMEOUT_MS;

  const token =
    typeof window !== "undefined" ? localStorage.getItem("token") : "";

  const isRawBody = data instanceof FormData || data instanceof URLSearchParams;

  const headers: Record<string, string> = {
    ...(token && { Authorization: `Bearer ${token}` }),
    ...(options.headers as Record<string, string>),
  };

  if (data && !isRawBody) {
    headers["Content-Type"] = "application/json";
  }

  let timeoutId: ReturnType<typeof setTimeout> | undefined;
  const controller = rest.signal ? undefined : new AbortController();
  if (controller) {
    timeoutId = setTimeout(() => controller.abort(), effectiveTimeoutMs);
  }

  try {
    const res = await fetch(`${API_BASE}${url}`, {
      ...rest,
      signal: controller?.signal ?? rest.signal,
      headers,
      body: isRawBody ? data : data ? JSON.stringify(data) : undefined,
    });

    if (res.status === 401) {
      if (typeof window !== "undefined") {
        localStorage.removeItem("token");
        window.location.href = "/login";
      }
      throw new ApiError(401, "Your session has expired. Please sign in again.");
    }

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const message = parseFastApiErrorBody(err, "Request failed. Please try again later.");
      throw new ApiError(res.status, message);
    }

    if (res.status === 204) {
      return null as T;
    }

    return res.json() as Promise<T>;
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new ApiError(408, "Request timed out. Please try again later.");
    }
    throw err;
  } finally {
    if (timeoutId) clearTimeout(timeoutId);
  }
}

/** REST helpers for *Api modules */
export const api = {
  get: <T = unknown>(url: string, opts?: Omit<FetchApiOptions, "method">) =>
    fetchApi<T>(url, { ...opts, method: "GET" }),

  post: <T = unknown>(url: string, data?: unknown, opts?: Omit<FetchApiOptions, "method">) =>
    fetchApi<T>(url, { ...opts, method: "POST", data }),

  put: <T = unknown>(url: string, data?: unknown, opts?: Omit<FetchApiOptions, "method">) =>
    fetchApi<T>(url, { ...opts, method: "PUT", data }),

  delete: <T = unknown>(url: string, opts?: Omit<FetchApiOptions, "method">) =>
    fetchApi<T>(url, { ...opts, method: "DELETE" }),
};
