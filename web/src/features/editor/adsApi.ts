/* The create page's calls to the server: brand, product, photo and ad. Kept apart from the page script so it can be tested.

Everything here is a plain request with the sign-in cookie. Nothing is invented on the way: the server writes the ad text,
draws the picture and saves the draft. */

import i18n from "@/shared/i18n";
import { apiFetch } from "@/shared/api/client";
import { readServerError, type ServerError } from "@/shared/api/apiError";
import { serverText } from "@/shared/i18n/serverWords";
import { allPages, type Page } from "@/shared/api/pages";
import type { components } from "@/shared/api/schema";

const { t } = i18n;

export type Fetch = (input: string, init?: RequestInit) => Promise<Response>;

export type Brand = { id: number; name: string; is_archived: boolean; logo_path?: string | null };
export type Product = {
  id: number;
  brand_id: number;
  name: string;
  price: string | null;
  original_price: string | null;
  currency: string;
  unit: string | null;
  key_features: string[];
  allowed_claims: string[];
  image_path: string | null;
  image_sha256?: string | null; // of the original photo
  has_cutout?: boolean; // whether there is a photo without its background
  updated_at?: string;
};
export type Ad = {
  id: number;
  product_id: number;
  product_name: string;
  status: "draft" | "needs_fix" | "verified" | "approved";
  headline: string | null;
  tagline: string | null;
  cta: string | null;
  description: string | null;
  language: "en" | "bn";
  size: string;
  template: string;
  background: string | null;
  cutout?: boolean; // the product is shown without its background
  layout?: Record<string, unknown> | null; // the user's own placement, as the server keeps it
  design?: components["schemas"]["AdDesign"] | null; // how a suggested ad was designed
  badge?: string | null; // these two only on suggested ads; their words cannot be edited
  contact?: string | null;
  post?: PostSaved | null; // the post texts the user wrote or edited, and the details they are written from
  copy_source: string;
  image_url: string;
  approved: boolean;
  created_at: string;
  updated_at: string;
};
export type PostSaved = { texts: Record<string, string>; info: Record<string, string> };
export type ProductInput = {
  name: string;
  price: string;
  currency: string;
  unit: string;
  original_price: string;
  key_features: string[];
  allowed_claims: string[];
};
export type AdChoices = {
  size: string;
  template: string;
  background: string | null;
  language: "en" | "bn";
  cutout?: boolean;
  layout?: Record<string, unknown> | null;
  post?: PostSaved | null;
};
export type AdText = { headline?: string; tagline?: string; cta?: string; description?: string };
export type CheckResult = "verified" | "issue_found" | "cannot_verify";
export type Check = {
  module: string;
  rule?: string;
  blocking?: boolean; // a problem stops the approval; else it is advice
  fixable?: boolean; // the ad's page can repair it
  result: CheckResult;
  severity: string | null;
  message: string;
  suggestion: string | null;
  evidence: Record<string, unknown> | null;
  code?: string | null; // names the message, and what it mentions
  values?: Record<string, unknown> | null;
};
/** The server's latest check of an ad. `current` is false once the ad changed after the check. */
export type Verification = {
  ad_id: number;
  result: CheckResult;
  current: boolean;
  checked_at: string;
  checks: Check[];
  not_checked: string[];
};

/** Long work the server runs outside the request (GET /jobs/{id}). */
type Job = {
  id: number;
  status: "queued" | "running" | "succeeded" | "failed";
  result: { ad_id: number; content_hash: string | null } | null;
  error: (Pick<ServerError, "message" | "details"> & { status: number; code: string; words?: unknown }) | null;
};
const POLL_MS = 1000;
const MAX_POLLS = 300; // about five minutes
const MAX_LOST_POLLS = 5; // in a row: a restarting server or a dropped connection
const SERVER_ERROR = 500;

export class ApiError extends Error {
  status: number;
  detail: unknown;
  /** The server's machine-readable reason, e.g. "not_verified". */
  code: string | null;
  /** Quoted when asking for help; the same id is in the server's log. */
  requestId: string | null;

  constructor(status: number, detail: unknown, code: string | null = null, requestId: string | null = null) {
    super(typeof detail === "string" ? detail : `HTTP ${String(status)}`);
    this.status = status;
    this.detail = detail;
    this.code = code;
    this.requestId = requestId;
  }
}

type Said = Pick<ServerError, "message" | "details"> & { words?: unknown };

/** The `detail` of an ApiError: the field problems of a refused form, the message with its extra fields, or the message. */
export function detailOf({ message, details, words }: Said): unknown {
  if (Array.isArray(details)) return details;
  return details || words ? { message, ...details, ...(words ? { words } : {}) } : message;
}

/** Same rule as the dashboard: the page's own host, or port 8000 when the page runs on the Vite dev port. */
export function apiBase(loc: Pick<Location, "hostname" | "port"> = window.location): string {
  const host = /^[\w.-]+$/.test(loc.hostname) ? loc.hostname : "localhost";
  return (loc.port === "5173" ? `http://${host}:8000` : "") + "/api/v1";
}

/** Paint the saved profile photo on the round navbar button (the letter stays underneath when there is none). */
export function showNavAvatar(btn: HTMLElement | null, user: { has_avatar?: boolean } | null): void {
  if (!btn) return;
  const has = !!(user && user.has_avatar);
  btn.style.backgroundImage = has ? `url("${apiBase()}/users/me/avatar?t=${String(Date.now())}")` : "";
  btn.classList.toggle("has-photo", has);
}

/** A sentence a person can read, from whatever shape the server's error took. */
export function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) return t("editor.error.offline");
  const d = error.detail;
  if (typeof d === "string" && d) return d;
  if (Array.isArray(d)) {
    const first = d[0] as { msg?: string; loc?: unknown[]; words?: unknown } | undefined;
    if (first?.msg) {
      const field = first.loc?.length ? String(first.loc[first.loc.length - 1]) : "";
      const text = serverText(first.msg, first.words);
      return field && field !== "body" ? `${serverText(field, { code: `part.${field}`, values: {} })}: ${text}` : text;
    }
  }
  if (d && typeof d === "object") {
    const o = d as { message?: string; words?: unknown; issues?: { message?: string; words?: unknown }[] };
    const issues = (o.issues ?? []).map((i) => serverText(i.message ?? "", i.words)).filter(Boolean);
    const message = o.message && serverText(o.message, o.words);
    if (message) return issues.length ? `${message} ${issues.join(" ")}` : message;
  }
  if (error.status === 401) return t("editor.error.signedOut");
  return t("editor.error.server", { status: error.status });
}

/** errorText plus the request id, so a person who reports the problem can quote it. */
export function errorWithRequestId(error: unknown): string {
  const text = errorText(error);
  return error instanceof ApiError && error.requestId ? t("editor.error.request", { text, id: error.requestId }) : text;
}

/** The product with its new photo, and what the server remarks about the photo. */
export type PhotoResult = { product?: Product; warnings?: { code: string }[] };

export type ApprovalInput = {
  phase: string;
  adId: number | null;
  report: Verification | null;
  approved: boolean;
  busy: boolean;
};

/** Which of Approve and Download the create page offers, and the sentence under them. The server enforces the same
rules (POST /ads/{id}/approve, GET /ads/{id}/download); this only keeps the buttons honest. */
export function approvalState(s: ApprovalInput): { canApprove: boolean; canDownload: boolean; hint: string } {
  const ready = s.phase === "done" && s.adId != null && !s.busy;
  const passed = !!s.report && s.report.current && s.report.result === "verified";
  const canApprove = ready && !s.approved && passed;
  const canDownload = ready && s.approved;
  let hint: string;
  if (s.phase !== "done" || s.adId == null) hint = t("editor.hint.none");
  else if (s.approved) hint = t("editor.hint.approved");
  else if (!s.report) hint = t("editor.status.checking");
  else if (!s.report.current) hint = t("editor.hint.changed");
  else if (s.report.result === "verified") hint = t("editor.hint.verified");
  else if (s.report.result === "issue_found") hint = t("editor.hint.issue_found");
  else hint = t("editor.hint.cannot_verify");
  return { canApprove, canDownload, hint };
}

/** The dashboard's short status name for a saved ad. */
export function dashStatus(status: Ad["status"]): "dr" | "fix" | "ver" | "ok" {
  return { draft: "dr", needs_fix: "fix", verified: "ver", approved: "ok" }[status] as "dr" | "fix" | "ver" | "ok";
}

const sameName = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

const sleep = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));

export function createAdsApi(
  fetchFn: Fetch = apiFetch,
  base: string = apiBase(),
  wait: (ms: number) => Promise<void> = sleep,
) {
  async function send(path: string, init: RequestInit = {}): Promise<Response> {
    const headers: Record<string, string> = { ...(init.headers as Record<string, string> | undefined) };
    if (typeof init.body === "string") headers["Content-Type"] = "application/json";
    const res = await fetchFn(base + path, { ...init, headers, credentials: "include" });
    if (!res.ok) {
      const error = readServerError(await res.json().catch(() => null));
      const requestId = error.requestId ?? res.headers.get("X-Request-ID") ?? null;
      throw new ApiError(res.status, detailOf(error), error.code, requestId);
    }
    return res;
  }
  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    return (await (await send(path, init)).json()) as T;
  }
  const list = <T>(path: string): Promise<T[]> => allPages((page) => request<Page<T>>(page), path);
  const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

  /** Wait for a job; a failed one throws the ApiError the request itself would have thrown. */
  async function finished(jobId: number): Promise<number> {
    let lost = 0;
    for (let poll = 0; poll < MAX_POLLS; poll++) {
      if (poll > 0) await wait(POLL_MS);
      let job: Job;
      try {
        job = await request<Job>(`/jobs/${String(jobId)}`);
        lost = 0;
      } catch (e) {
        if ((e instanceof ApiError && e.status < SERVER_ERROR) || ++lost >= MAX_LOST_POLLS) throw e;
        continue;
      }
      if (job.status === "succeeded" && job.result) return job.result.ad_id;
      if (job.error) throw new ApiError(job.error.status, detailOf(job.error), job.error.code);
    }
    throw new ApiError(504, t("editor.error.slow"));
  }

  /** Ask for long work as a job (202) and return the ad it made; a server that did it at once sends the ad itself. */
  async function longWork(path: string, body: unknown): Promise<Ad> {
    const init = json("POST", body);
    const res = await send(path, { ...init, headers: { Prefer: "respond-async" } });
    if (res.status !== 202) return (await res.json()) as Ad;
    const { job_id } = (await res.json()) as { job_id: number };
    return request<Ad>(`/ads/${String(await finished(job_id))}`);
  }

  /** Optional fields: an empty box means "not given", so it is sent as null (clears an old value on an existing product). */
  const productBody = (p: ProductInput) => ({
    name: p.name.trim(),
    price: p.price.trim(),
    currency: p.currency,
    unit: p.unit.trim() || null,
    original_price: p.original_price.trim() || null,
    key_features: p.key_features,
    allowed_claims: p.allowed_claims,
  });

  return {
    listBrands: () => list<Brand>("/brands"),
    listProducts: (brandId?: number) =>
      list<Product>(brandId == null ? "/products" : `/products?brand_id=${String(brandId)}`),
    getProduct: (id: number) => request<Product>(`/products/${String(id)}`),

    /** The user's brand with this name (any capitalisation), made if it does not exist yet. */
    async ensureBrand(name: string): Promise<Brand> {
      const existing = (await this.listBrands()).find((b) => !b.is_archived && sameName(b.name, name));
      return existing ?? request<Brand>("/brands", json("POST", { name: name.trim() }));
    },

    /** The product of this brand with this name, updated to what the form says, or made if it is new. */
    async saveProduct(brandId: number, input: ProductInput): Promise<Product> {
      const body = productBody(input);
      const existing = (await this.listProducts(brandId)).find((p) => sameName(p.name, input.name));
      if (existing) return request<Product>(`/products/${String(existing.id)}`, json("PATCH", body));
      return request<Product>("/products", json("POST", { ...body, brand_id: brandId }));
    },

    /** The original file, untouched. */
    uploadPhoto(productId: number, file: Blob): Promise<PhotoResult> {
      const form = new FormData();
      form.append("file", file, (file as File).name || "photo");
      return request<PhotoResult>(`/products/${String(productId)}/image`, { method: "POST", body: form });
    },

    /** The photo without its background; the server takes only its outline. `sha256` names the photo it was made from. */
    uploadCutout(productId: number, cutout: Blob, sha256: string): Promise<Product> {
      const form = new FormData();
      form.append("photo_sha256", sha256);
      form.append("file", cutout, "cutout");
      return request<Product>(`/products/${String(productId)}/cutout`, { method: "POST", body: form });
    },
    cutoutUrl: (productId: number, version: string) =>
      `${base}/products/${String(productId)}/cutout?v=${encodeURIComponent(version)}`,
    /** The bytes of the stored photo. `direct`: the page may show pictures from the bucket, but not read them. */
    photoFile: async (productId: number) => (await send(`/products/${String(productId)}/photo?direct=true`)).blob(),

    uploadLogo(brandId: number, file: Blob): Promise<Brand> {
      const form = new FormData();
      form.append("file", file, (file as File).name || "logo");
      return request<{ brand: Brand }>(`/brands/${String(brandId)}/logo`, { method: "POST", body: form }).then(
        (r) => r.brand,
      );
    },
    logoUrl: (brandId: number) => `${base}/brands/${String(brandId)}/logo?t=${String(Date.now())}`,

    createAd: (productId: number, choices: AdChoices) => longWork(`/products/${String(productId)}/ads`, choices),
    updateAd: (id: number, changes: Partial<AdChoices> & AdText) =>
      request<Ad>(`/ads/${String(id)}`, json("PATCH", changes)),
    aiBackgrounds: () =>
      request<{ available: boolean; daily_limit: number; moods: { key: string; label: string }[] }>("/ai/backgrounds"),
    makeAiBackground: (id: number, mood: string) => longWork(`/ads/${String(id)}/ai-background`, { mood }),
    backgroundUrl: (adId: number, version?: string) =>
      `${base}/ads/${String(adId)}/background${version ? `?v=${encodeURIComponent(version)}` : ""}`,
    rewriteText: (id: number, field: "headline" | "tagline" | "cta" | "description") =>
      longWork(`/ads/${String(id)}/rewrite`, { field }),
    getAd: (id: number) => request<Ad>(`/ads/${String(id)}`),
    verifyAd: (id: number) => request<Verification>(`/ads/${String(id)}/verify`, { method: "POST" }),
    /** The latest check, or null when the ad was never checked. */
    getVerification: (id: number) =>
      request<Verification>(`/ads/${String(id)}/verification`).catch((e: unknown) => {
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      }),
    approveAd: (id: number) => request<Ad>(`/ads/${String(id)}/approve`, { method: "POST" }),
    /** The approved picture as a file; the server refuses (409 not_approved) unless the approval is still valid. */
    downloadAd: async (id: number) => (await send(`/ads/${String(id)}/download`)).blob(),
    listAds: () => list<Ad>("/ads"),
    imageUrl: (adId: number, version?: string) =>
      `${base}/ads/${String(adId)}/image${version ? `?v=${encodeURIComponent(version)}` : ""}`,
    photoUrl: (productId: number) => `${base}/products/${String(productId)}/photo`,
  };
}

export type AdsApi = ReturnType<typeof createAdsApi>;
