import { describe, expect, it } from "vitest";

import { ApiError, apiBase, createAdsApi, dashStatus, errorText, showNavAvatar } from "./adsApi";

type Call = { url: string; method: string; body: unknown; credentials?: RequestCredentials };

/** A fake server: each reply is [status, json]; calls are recorded in order. */
function fake(replies: Array<[number, unknown]>) {
  const calls: Call[] = [];
  const f = async (url: string, init: RequestInit = {}) => {
    const body = typeof init.body === "string" ? JSON.parse(init.body) : init.body;
    calls.push({ url, method: init.method ?? "GET", body, credentials: init.credentials });
    const [status, data] = replies.shift() ?? [500, { detail: "no reply" }];
    return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
  };
  return { api: createAdsApi(f, "/api/v1"), calls };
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

describe("brand and product", () => {
  it("reuses a brand with the same name in any capitalisation", async () => {
    const { api, calls } = fake([[200, [{ id: 4, name: "Shonar Gram", is_archived: false }]]]);
    expect((await api.ensureBrand("  shonar gram ")).id).toBe(4);
    expect(calls).toHaveLength(1);
  });

  it("makes the brand when it is new, and never reuses an archived one", async () => {
    const { api, calls } = fake([
      [200, [{ id: 4, name: "Old", is_archived: true }]],
      [201, { id: 9, name: "Old", is_archived: false }],
    ]);
    expect((await api.ensureBrand("Old")).id).toBe(9);
    expect(calls[1]).toMatchObject({ method: "POST", url: "/api/v1/brands", body: { name: "Old" } });
  });

  it("creates a new product, sending empty optional boxes as null", async () => {
    const { api, calls } = fake([
      [200, []],
      [201, { id: 5 }],
    ]);
    await api.saveProduct(2, input);
    expect(calls[1].body).toMatchObject({ brand_id: 2, name: "Mustard Oil", price: "285", unit: null, original_price: null });
    expect(calls[1].credentials).toBe("include");
  });

  it("updates the product of the same name instead of making a second one", async () => {
    const { api, calls } = fake([
      [200, [{ id: 7, name: "mustard oil" }]],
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
    expect(calls[0]).toMatchObject({ method: "PATCH", url: "/api/v1/ads/1", body: { headline: "New", background: null } });
  });

  it("builds picture addresses", () => {
    const { api } = fake([]);
    expect(api.imageUrl(3)).toBe("/api/v1/ads/3/image");
    expect(api.imageUrl(3, "2026-12-07T01:00:00Z")).toContain("?v=2026-12-07T01%3A00%3A00Z");
    expect(api.photoUrl(8)).toBe("/api/v1/products/8/photo");
  });

  it("turns a server refusal into an ApiError with the detail", async () => {
    const { api } = fake([[422, { detail: "Unknown size 'huge'." }]]);
    await expect(api.getAd(1)).rejects.toMatchObject({ status: 422, detail: "Unknown size 'huge'." });
  });
});

describe("messages and names", () => {
  it("reads a plain message, a product-not-ready answer and a validation list", () => {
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
    const { api, calls } = fake([[409, { detail: "The AI could not write new text right now. Your text is unchanged." }]]);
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
