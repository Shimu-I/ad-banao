/** Calls the AdBanao API at the page's own address (/api/v1). The sign-in cookie travels automatically. */

export class ApiError extends Error {
  status: number;
  code: string;
  requestId: string | null;

  constructor(message: string, status: number, code: string, requestId: string | null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

type ErrorBody = {
  detail?: string | { code?: string; message?: string } | unknown;
  code?: string;
  request_id?: string;
};

function messageFrom(body: ErrorBody | null, fallback: string): string {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object" && "message" in detail && typeof detail.message === "string") {
    return detail.message;
  }
  return fallback;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`/api/v1${path}`, { ...init, headers });
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = null;
  }
  if (!response.ok) {
    const error = (body ?? null) as ErrorBody | null;
    throw new ApiError(
      messageFrom(error, `Request failed (${response.status}).`),
      response.status,
      error?.code ?? "error",
      error?.request_id ?? response.headers.get("X-Request-ID"),
    );
  }
  return body as T;
}
