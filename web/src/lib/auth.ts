/** The sign-in calls the pages use. The browser keeps the httpOnly cookie, so no password or token is ever stored here. */

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function apiBase(): string {
  const host = /^[\w.-]+$/.test(window.location.hostname) ? window.location.hostname : "localhost";
  const override = (window as unknown as { ADBANAO_API?: string }).ADBANAO_API;
  const base = override != null ? override : window.location.port === "5173" ? `http://${host}:8000` : "";
  return `${base.replace(/\/$/, "")}/api/v1`;
}

/** FastAPI sends {detail: "text"} or, for validation, {detail: [{msg: "..."}]}. */
function messageOf(body: unknown, status: number): string {
  const d = (body as { detail?: unknown } | null)?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d.length) {
    return d
      .map((e: { msg?: unknown }) => String(e.msg || "").replace(/^Value error, /, ""))
      .filter(Boolean)
      .join(" ");
  }
  return status >= 500 ? "Something went wrong on our side. Try again." : "Request failed.";
}

export async function request<T = unknown>(method: string, path: string, data?: unknown): Promise<T> {
  const init: RequestInit = { method, credentials: "include", headers: {} };
  if (data !== undefined) {
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
    init.body = JSON.stringify(data);
  }
  let res: Response;
  try {
    res = await fetch(apiBase() + path, init);
  } catch {
    throw new ApiError("Cannot reach the server. Check your connection and try again.", 0);
  }
  if (res.status === 204) return null as T;
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(messageOf(body, res.status), res.status);
  return body as T;
}

export const adminLogin = (email: string, password: string, secretWord: string) =>
  request("POST", "/auth/admin-login", { email, password, secret_word: secretWord });
