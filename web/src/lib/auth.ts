/** The sign-in calls the pages use. The browser keeps the httpOnly cookie, so no password or token is ever stored here. */

export class ApiError extends Error {
  status: number;
  /** The server's machine-readable reason, such as "email_typo", when it sent one. */
  code?: string;
  detail?: unknown;
  constructor(message: string, status: number, code?: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.detail = detail;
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
  if (d && typeof (d as { message?: unknown }).message === "string") return (d as { message: string }).message;
  if (Array.isArray(d) && d.length) {
    return d
      .map((e: { msg?: unknown }) => String(e.msg || "").replace(/^Value error, /, ""))
      .filter(Boolean)
      .join(" ");
  }
  return status >= 500 ? "Something went wrong on our side. Try again." : "Request failed.";
}

export async function request<T = unknown>(method: string, path: string, data?: unknown): Promise<T> {
  if (method !== "GET") forgetMe(); // anything that changes data may change who the person is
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
  if (!res.ok) {
    const b = body as { code?: string; detail?: unknown } | null;
    throw new ApiError(messageOf(body, res.status), res.status, b?.code, b?.detail);
  }
  return body as T;
}

export const adminLogin = (email: string, password: string, secretWord: string) =>
  request("POST", "/auth/admin-login", { email, password, secret_word: secretWord }).finally(() => forgetMe());

export interface User {
  id: number;
  email: string;
  display_name: string | null;
  business_name: string | null;
  phone: string | null;
  language: string | null;
  role: string;
  has_avatar?: boolean;
  needs_email_verification?: boolean;
}

export const login = (email: string, password: string) =>
  request("POST", "/auth/login", { email, password }).finally(() => {
    forgetMe();
    lastUser = null;
  });
/** confirmEmailDomain: the person saw "Did you mean ...?" and keeps the domain they typed. */
export const signup = (
  email: string,
  password: string,
  displayName: string,
  businessName: string | null,
  confirmEmailDomain: boolean,
) =>
  request("POST", "/auth/signup", {
    email,
    password,
    display_name: displayName,
    business_name: businessName || null,
    confirm_email_domain: !!confirmEmailDomain,
  }).finally(forgetMe);
// The person is asked for once and remembered for a few seconds, so moving between pages does not wait for the
// same answer again. Any change of sign-in or profile clears it.
const ME_TTL_MS = 15_000;
let meCache: { at: number; value: Promise<User> } | null = null;
export const forgetMe = () => {
  meCache = null;
};
// The last person seen on this tab, so the next page can draw the header and its lists at once and refresh them quietly.
// Cleared when someone signs in, up or out.
let lastUser: User | null = null;
export const knownUser = (): User | null => lastUser;
export const me = (): Promise<User> => {
  if (meCache && Date.now() - meCache.at < ME_TTL_MS) return meCache.value;
  const value = request<User>("GET", "/users/me").then((u) => (lastUser = u));
  meCache = { at: Date.now(), value };
  value.catch(() => {
    if (meCache?.value === value) meCache = null;
  });
  return value;
};
export const logout = () =>
  request("POST", "/auth/logout").finally(() => {
    forgetMe();
    lastUser = null;
  });
export const updateProfile = (fields: Record<string, unknown>) =>
  request<User>("PATCH", "/users/me", fields).finally(forgetMe);
export const changePassword = (current: string, next: string) =>
  request("POST", "/users/me/password", { current_password: current, new_password: next }).finally(forgetMe);

/** For pages that need a signed-in person: sends visitors who are not signed in to the sign-in page. */
export function requireUser(signinUrl = "/index.html#signin"): Promise<User> {
  return me().catch((err: unknown) => {
    if (err instanceof ApiError && err.status === 401) window.location.href = signinUrl;
    throw err;
  });
}

export { apiBase };
