/**
 * Turn raw FastAPI/Pydantic errors into user-facing messages.
 */

const VALUE_ERROR_PREFIX = /^value error\s*,\s*/i;

/** Matches backend UserCreate validation for forms */
export const PASSWORD_MIN_LENGTH = 8;

export function humanizeApiErrorMessage(raw: string): string {
  if (!raw || typeof raw !== "string") return raw;
  let s = raw.trim();
  s = s.replace(VALUE_ERROR_PREFIX, "").trim();

  const map: Record<string, string> = {
    "Not Found": "Content not found",
    "Internal Server Error": "Service temporarily unavailable. Please try again later.",
    Unauthorized: "You do not have permission to perform this action",
    Forbidden: "You do not have permission to perform this action",
  };
  if (map[s]) return map[s];

  return s;
}

export function humanizeApiErrorMessagesJoined(parts: string[]): string {
  return parts.map((p) => humanizeApiErrorMessage(p)).filter(Boolean).join("; ");
}

/** Parse FastAPI error JSON from fetch (same as fetchApi) */
export function parseFastApiErrorBody(
  err: { detail?: unknown },
  fallback: string,
): string {
  const detail = err.detail;
  if (typeof detail === "string") return humanizeApiErrorMessage(detail);
  if (Array.isArray(detail) && detail.length > 0) {
    return (
      humanizeApiErrorMessagesJoined(
        detail.map((e: { msg?: string }) => e.msg || ""),
      ) || fallback
    );
  }
  if (detail && typeof detail === "object" && "msg" in detail) {
    return humanizeApiErrorMessage((detail as { msg?: string }).msg || fallback);
  }
  return fallback;
}
