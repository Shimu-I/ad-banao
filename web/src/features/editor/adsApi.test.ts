import { describe, expect, it } from "vitest";

import {
  ApiError,
  apiBase,
  approvalState,
  createAdsApi,
  dashStatus,
  errorText,
  errorWithRequestId,
  showNavAvatar,
  type Verification,
} from "./adsApi";

type Call = { url: string; method: string; body: unknown; credentials?: RequestCredentials };

/** A fake server: each reply is [status, json]; calls are recorded in order. */
function fake(replies: Array<[number, unknown]>) {
  const calls: Call[] = [];
  const headers: Array<HeadersInit | undefined> = [];
  const f = async (url: string, init: RequestInit = {}) => {
    const body: unknown = typeof init.body === "string" ? JSON.parse(init.body) : init.body;
    calls.push({ url, method: init.method ?? "GET", body, credentials: init.credentials });
    headers.push(init.headers);
    const [status, data] = replies.shift() ?? [500, { error: { message: "no reply" } }];
    return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
  };
  return { api: createAdsApi(f, "/api/v1", async () => undefined), calls, headers };
}

const input = {
  name: "Mustard Oil",
  price: "285",
  currency: "BDT",
  unit: "",
  original_price: "",
  key_features: ["Cold pressed"],
  allowed_claims: [],
};

/** A list the server answers in one page. */
const page = (items: unknown[]) => ({ items, next_cursor: null });

describe("brand and product", () => {
  it("reuses a brand with the same name in any capitalisation", async () => {
    const { api, calls } = fake([[200, page([{ id: 4, name: "Shonar Gram", is_archived: false }])]]);
    expect((await api.ensureBrand("  shonar gram ")).id).toBe(4);
    expect(calls).toHaveLength(1);
  });

  it("makes the brand when it is new, and never reuses an archived one", async () => {
    const { api, calls } = fake([
      [200, page([{ id: 4, name: "Old", is_archived: true }])],
      [201, { id: 9, name: "Old", is_archived: false }],
    ]);
    expect((await api.ensureBrand("Old")).id).toBe(9);
    expect(calls[1]).toMatchObject({ method: "POST", url: "/api/v1/brands", body: { name: "Old" } });
  });

  it("creates a new product, sending empty optional boxes as null", async () => {
    const { api, calls } = fake([
      [200, page([])],
      [201, { id: 5 }],
    ]);
    await api.saveProduct(2, input);
    expect(calls[1].body).toMatchObject({
      brand_id: 2,
      name: "Mustard Oil",
      price: "285",
      unit: null,
      original_price: null,
    });
    expect(calls[1].credentials).toBe("include");
  });

  it("updates the product of the same name instead of making a second one", async () => {
    const { api, calls } = fake([
      [200, page([{ id: 7, name: "mustard oil" }])],
      [200, { id: 7 }],
    ]);
    await api.saveProduct(2, { ...input, unit: "500 g" });
    expect(calls[1]).toMatchObject({ method: "PATCH", url: "/api/v1/products/7" });
    expect((calls[1].body as { unit: string }).unit).toBe("500 g");
  });
});

describe("ads", () => {
  it("asks the server for the ad with the user's choices and nothing else", async () => {
    const { api, calls } = fake([[201, { id: 1 }]]);
    await api.createAd(5, { size: "ig", template: "sunrise", background: null, language: "bn" });
    expect(calls[0]).toMatchObject({
      method: "POST",
      url: "/api/v1/products/5/ads",
      body: { size: "ig", template: "sunrise", background: null, language: "bn" },
    });
  });

  it("sends only the changed fields when saving an edit", async () => {
    const { api, calls } = fake([[200, { id: 1 }]]);
    await api.updateAd(1, { headline: "New", background: null });
    expect(calls[0]).toMatchObject({
      method: "PATCH",
      url: "/api/v1/ads/1",
      body: { headline: "New", background: null },
    });
  });

  it("builds picture addresses", () => {
    const { api } = fake([]);
    expect(api.imageUrl(3)).toBe("/api/v1/ads/3/image");
    expect(api.imageUrl(3, "2026-12-07T01:00:00Z")).toContain("?v=2026-12-07T01%3A00%3A00Z");
    expect(api.photoUrl(8)).toBe("/api/v1/products/8/photo");
  });

  it("[UT-WEB-002] turns a server refusal into an ApiError with the detail", async () => {
    const { api } = fake([[422, { error: { message: "Unknown size 'huge'." } }]]);
    await expect(api.getAd(1)).rejects.toMatchObject({ status: 422, detail: "Unknown size 'huge'." });
  });
});

describe("messages and names", () => {
  it("[UT-WEB-002] reads a plain message, a product-not-ready answer and a validation list", () => {
    expect(errorText(new ApiError(404, "Product not found"))).toBe("Product not found");
    expect(
      errorText(
        new ApiError(422, {
          message: "The product is not ready for an ad.",
          issues: [{ message: "No product photo: a visual ad cannot be created." }],
        }),
      ),
    ).toBe("The product is not ready for an ad. No product photo: a visual ad cannot be created.");
    expect(errorText(new ApiError(422, [{ msg: "must be greater than zero", loc: ["body", "price"] }]))).toBe(
      "price: must be greater than zero",
    );
  });

  it("has a kind sentence for everything else", () => {
    expect(errorText(new TypeError("Failed to fetch"))).toMatch(/connection/);
    expect(errorText(new ApiError(401, null))).toMatch(/signed out/);
    expect(errorText(new ApiError(500, null))).toMatch(/500/);
  });

  it("maps server statuses to the dashboard's names", () => {
    expect(["draft", "needs_fix", "verified", "approved"].map((s) => dashStatus(s as never))).toEqual([
      "dr",
      "fix",
      "ver",
      "ok",
    ]);
  });

  it("uses port 8000 only when the page runs on the Vite dev port", () => {
    expect(apiBase({ hostname: "adbanao.onrender.com", port: "" })).toBe("/api/v1");
    expect(apiBase({ hostname: "localhost", port: "5173" })).toBe("http://localhost:8000/api/v1");
    expect(apiBase({ hostname: "bad host!", port: "5173" })).toBe("http://localhost:8000/api/v1");
  });
});

describe("rewrite with AI", () => {
  it("asks for one text and shows the server's reason when no AI is available", async () => {
    const { api, calls } = fake([
      [409, { error: { message: "The AI could not write new text right now. Your text is unchanged." } }],
    ]);
    let message = "";
    try {
      await api.rewriteText(7, "headline");
    } catch (e) {
      message = errorText(e);
    }
    expect(calls[0]).toMatchObject({ url: "/api/v1/ads/7/rewrite", method: "POST", body: { field: "headline" } });
    expect(message).toContain("unchanged");
  });
});

describe("long work as a job", () => {
  const job = (status: string, more = {}) => ({ id: 3, status, result: null, error: null, ...more });

  it("asks for a job, polls it and returns the finished ad", async () => {
    const { api, calls, headers } = fake([
      [202, { job_id: 3, status: "queued" }],
      [200, job("queued")],
      [200, job("running")],
      [200, job("succeeded", { result: { ad_id: 9, content_hash: "x" } })],
      [200, { id: 9, headline: "Done" }],
    ]);
    const ad = await api.createAd(5, { size: "fb", template: "forest", background: null, language: "en" });
    expect(ad).toMatchObject({ id: 9, headline: "Done" });
    expect(headers[0]).toMatchObject({ Prefer: "respond-async" });
    expect(calls.map((c) => c.url).slice(1)).toEqual([
      "/api/v1/jobs/3",
      "/api/v1/jobs/3",
      "/api/v1/jobs/3",
      "/api/v1/ads/9",
    ]);
  });

  it("shows a failed job's reason like a refused request", async () => {
    const { api } = fake([
      [202, { job_id: 3, status: "queued" }],
      [
        200,
        job("failed", { error: { status: 429, code: "rate_limited", message: "Try again tomorrow.", details: null } }),
      ],
    ]);
    const error = await api.makeAiBackground(7, "festive").catch((e: unknown) => e);
    expect(error).toMatchObject({ status: 429, code: "rate_limited" });
    expect(errorText(error)).toBe("Try again tomorrow.");
  });

  it("survives a short outage while polling, but not a real refusal", async () => {
    const { api } = fake([
      [202, { job_id: 3, status: "queued" }],
      [503, { error: { message: "restarting" } }],
      [200, job("succeeded", { result: { ad_id: 9, content_hash: "x" } })],
      [200, { id: 9 }],
    ]);
    expect((await api.rewriteText(9, "cta")).id).toBe(9);
    const gone = fake([
      [202, { job_id: 3, status: "queued" }],
      [404, { error: { message: "Job not found" } }],
    ]);
    await expect(gone.api.rewriteText(9, "cta")).rejects.toMatchObject({ status: 404 });
  });

  it("stops waiting after five minutes", async () => {
    const { api } = fake([
      [202, { job_id: 3, status: "queued" }],
      ...Array.from({ length: 400 }, (): [number, unknown] => [200, job("running")]),
    ]);
    await expect(api.rewriteText(9, "cta")).rejects.toMatchObject({ status: 504 });
  });
});

describe("navbar avatar", () => {
  it("paints the saved photo and marks the button", () => {
    const btn = document.createElement("button");
    showNavAvatar(btn, { has_avatar: true });
    expect(btn.classList.contains("has-photo")).toBe(true);
    expect(btn.style.backgroundImage).toContain("/api/v1/users/me/avatar");
  });
  it("keeps the letter when there is no photo", () => {
    const btn = document.createElement("button");
    btn.classList.add("has-photo");
    showNavAvatar(btn, { has_avatar: false });
    expect(btn.classList.contains("has-photo")).toBe(false);
    expect(btn.style.backgroundImage).toBe("");
  });
});

const REPORT: Verification = {
  ad_id: 7,
  result: "verified",
  current: true,
  checked_at: "2026-12-16T10:00:00Z",
  checks: [
    {
      module: "price",
      result: "verified",
      severity: null,
      message: "The price matches.",
      suggestion: null,
      evidence: null,
    },
  ],
  not_checked: ["OCR is not built yet."],
};

describe("verification, approval and download", () => {
  it("runs the server's checks and returns its report", async () => {
    const { api, calls } = fake([[200, REPORT]]);
    expect(await api.verifyAd(7)).toEqual(REPORT);
    expect(calls[0]).toMatchObject({ url: "/api/v1/ads/7/verify", method: "POST", credentials: "include" });
  });

  it("asks the server to approve, and keeps its code and request id when it refuses", async () => {
    const { api, calls } = fake([
      [200, { id: 7, approved: true, status: "approved" }],
      [409, { error: { code: "not_verified", message: "Check the ad first.", request_id: "rq1" } }],
    ]);
    expect((await api.approveAd(7)).approved).toBe(true);
    expect(calls[0]).toMatchObject({ url: "/api/v1/ads/7/approve", method: "POST" });
    const err = await api.approveAd(7).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).code).toBe("not_verified");
    expect((err as ApiError).requestId).toBe("rq1");
    expect(errorWithRequestId(err)).toBe("Check the ad first. (request id rq1)");
    expect(errorWithRequestId(new Error("x"))).toBe(errorText(new Error("x")));
  });

  it("downloads the approved picture from the gated address, and reports a refusal", async () => {
    const png = new Uint8Array([0x89, 0x50, 0x4e, 0x47]);
    const urls: string[] = [];
    const replies = [
      new Response(png, { status: 200, headers: { "Content-Type": "image/png" } }),
      new Response(
        JSON.stringify({
          error: { code: "not_approved", message: "Approve the ad first.", request_id: "rq2" },
        }),
        {
          status: 409,
          headers: { "Content-Type": "application/json" },
        },
      ),
    ];
    const api = createAdsApi(async (url) => {
      urls.push(url);
      return replies.shift() as Response;
    }, "/api/v1");
    const blob = await api.downloadAd(7);
    expect(new Uint8Array(await blob.arrayBuffer())).toEqual(png);
    expect(urls[0]).toBe("/api/v1/ads/7/download");
    const err = (await api.downloadAd(7).catch((e: unknown) => e)) as ApiError;
    expect(err.status).toBe(409);
    expect(err.code).toBe("not_approved");
    expect(errorWithRequestId(err)).toBe("Approve the ad first. (request id rq2)");
  });
});

describe("approvalState", () => {
  const base = { phase: "done", adId: 7, report: REPORT, approved: false, busy: false };

  it("allows Approve only for a current, verified report, and Download only after approval", () => {
    expect(approvalState(base)).toMatchObject({ canApprove: true, canDownload: false });
    expect(approvalState({ ...base, approved: true })).toMatchObject({ canApprove: false, canDownload: true });
  });

  it("blocks both while there is no ad, no report, a stale or failed report, or work in progress", () => {
    const blocked = [
      { ...base, phase: "empty" },
      { ...base, adId: null },
      { ...base, report: null },
      { ...base, report: { ...REPORT, current: false } },
      { ...base, report: { ...REPORT, result: "issue_found" as const } },
      { ...base, report: { ...REPORT, result: "cannot_verify" as const } },
      { ...base, busy: true },
    ];
    for (const state of blocked)
      expect(approvalState(state), JSON.stringify(state)).toMatchObject({ canApprove: false, canDownload: false });
    expect(approvalState({ ...base, approved: true, busy: true }).canDownload).toBe(false);
  });

  it("says what to do next", () => {
    expect(approvalState({ ...base, phase: "empty" }).hint).toBe("Create your ad first.");
    expect(approvalState({ ...base, report: null }).hint).toBe("Checking your ad…");
    expect(approvalState(base).hint).toBe("All checks passed. Approve the ad to download it.");
    expect(approvalState({ ...base, report: { ...REPORT, result: "issue_found" } }).hint).toBe(
      "Fix the problems above, then check again.",
    );
    expect(approvalState({ ...base, report: { ...REPORT, result: "cannot_verify" } }).hint).toBe(
      "Some checks could not be done, so the ad cannot be approved yet.",
    );
    expect(approvalState({ ...base, report: { ...REPORT, current: false } }).hint).toBe(
      "You changed the ad. It is checked again once it is saved.",
    );
    expect(approvalState({ ...base, approved: true }).hint).toBe("Approved. You can download it now.");
  });
});
