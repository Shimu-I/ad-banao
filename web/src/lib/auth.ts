import { readServerError, type ServerError } from "@/shared/api/apiError";

/** The sign-in calls the pages use. The browser keeps the httpOnly cookie, so no password or token is ever stored here. */

export class ApiError extends Error {
  status: number;
  /** The server's machine-readable reason, such as "email_typo", when it sent one. */
  code?: string;
  /** Extra fields of the refusal, such as the `suggestion` of "email_typo". */
  details?: unknown;
  constructor(message: string, status: number, code?: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function apiBase(): string {
  const host = /^[\w.-]+$/.test(window.location.hostname) ? window.location.hostname : "localhost";
  const override = (window as unknown as { ADBANAO_API?: string }).ADBANAO_API;
  const base = override != null ? override : window.location.port === "5173" ? `http://${host}:8000` : "";
  return `${base.replace(/\/$/, "")}/api/v1`;
}

/** A refused form lists its problems, which say more than the message; otherwise the message. */
function messageOf({ message, details }: ServerError, status: number): string {
  if (Array.isArray(details) && details.length) {
    return (details as { msg?: unknown }[])
      .map((e) => String(e.msg || "").replace(/^Value error, /, ""))
      .filter(Boolean)
      .join(" ");
  }
  if (message) return message;
  return status >= 500 ? "Something went wrong on our side. Try again." : "Request failed.";
}

export async function request<T = unknown>(method: string, path: string, data?: unknown): Promise<T> {
  if (method !== "GET") {
    forgetMe(); // anything that changes data may change who the person is
    if (path.startsWith("/auth/")) lastUser = null; // signing in, up or out: nobody is "the last person seen" any more
  }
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
    const error = readServerError(body);
    throw new ApiError(messageOf(error, res.status), res.status, error.code ?? undefined, error.details);
  }
  return body as T;
}

export const adminLogin = (email: string, password: string, secretWord: string) =>
  request("POST", "/auth/admin-login", { email, password, secret_word: secretWord });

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

export const login = (email: string, password: string) => request("POST", "/auth/login", { email, password });
/** The answer to a sign-up when email is set up: a code was emailed and no account exists yet (HTTP 202). */
export interface PendingSignup {
  status: "code_sent";
  email: string;
  signup_token: string;
  code_minutes: number;
  resend_after: number;
}

export const isPendingSignup = (answer: unknown): answer is PendingSignup =>
  typeof answer === "object" && answer !== null && "signup_token" in answer;

/**
 * confirmEmailDomain: the person saw "Did you mean ...?" and keeps the domain they typed.
 * Resolves with the new User (email not set up on the server: signed in at once) or a PendingSignup (type the code).
 */
export const signup = (
  email: string,
  password: string,
  displayName: string,
  businessName: string | null,
  confirmEmailDomain: boolean,
) =>
  request<User | PendingSignup>("POST", "/auth/signup", {
    email,
    password,
    display_name: displayName,
    business_name: businessName || null,
    confirm_email_domain: !!confirmEmailDomain,
  });
/** The emailed code: the right one creates the account and signs the person in. */
export const signupVerify = (signupToken: string, code: string) =>
  request<User>("POST", "/auth/signup/verify", { signup_token: signupToken, code });
/** Email a new code for the same sign-up (one a minute). */
export const signupResend = (signupToken: string) =>
  request("POST", "/auth/signup/resend", { signup_token: signupToken });
// The person is asked for once and remembered for a few seconds, so moving between pages does not wait for the
// same answer again. Any change (see request) clears it.
const ME_TTL_MS = 15_000;
let meCache: { at: number; value: Promise<User> } | null = null;
export const forgetMe = () => {
  meCache = null;
};
// The last person seen on this tab, so the next page can draw the header and its lists at once and refresh them quietly.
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
export const logout = () => request("POST", "/auth/logout");
export const updateProfile = (fields: Record<string, unknown>) => request<User>("PATCH", "/users/me", fields);
export const changePassword = (current: string, next: string) =>
  request("POST", "/users/me/password", { current_password: current, new_password: next });

const SUSPENDED_KEY = "adbanao-suspended";

/** True when the API refused a request because an admin suspended this account. */
export const isSuspended = (err: unknown): boolean =>
  err instanceof ApiError && err.status === 403 && /suspended/i.test(err.message);

/** The sign-in form shows "this account has been suspended" once, after a page sent the person there. */
export function takeSuspendedNotice(storage: Storage = sessionStorage): boolean {
  try {
    const on = storage.getItem(SUSPENDED_KEY) === "1";
    storage.removeItem(SUSPENDED_KEY);
    return on;
  } catch {
    return false;
  }
}

/** For pages that need a signed-in person: sends visitors who are not signed in, or whose account an admin
 * suspended, to the sign-in page (which then says the account is suspended). */
export function requireUser(signinUrl = "/index.html#signin"): Promise<User> {
  return me().catch((err: unknown) => {
    if (isSuspended(err)) {
      try {
        sessionStorage.setItem(SUSPENDED_KEY, "1");
      } catch {
        /* storage unavailable: the sign-in form says it when they try */
      }
      window.location.href = signinUrl;
    } else if (err instanceof ApiError && err.status === 401) window.location.href = signinUrl;
    throw err;
  });
}

export { apiBase };
