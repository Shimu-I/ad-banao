import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { removeBackground } from "../cutout";
import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { testSpec } from "../testing/spec";
import { Create } from "./Create";

vi.mock("../cutout", () => ({
  cutoutEnabled: () => true,
  cutoutSupported: () => true,
  removeBackground: vi.fn(),
}));
vi.mock("@/shared/lib/photoPrep", () => ({ prepareForUpload: (file: File) => Promise.resolve(file) }));

const ad = {
  id: 7,
  product_id: 3,
  headline: "Pure oil",
  tagline: "Fresh",
  cta: "Order",
  description: "Pressed at home",
  language: "en",
  size: "fb",
  template: "cream",
  background: null as string | null,
  layout: null as Record<string, unknown> | null,
  post: null as Record<string, unknown> | null,
  copy_source: "groq",
  approved: false,
  updated_at: "v1",
};
const brand = { id: 2, name: "Shonar Gram", is_archived: false, logo_path: null as string | null };
const product = {
  id: 3,
  brand_id: 2,
  name: "Oil",
  price: "285",
  original_price: "300",
  currency: "BDT",
  unit: "500 g",
  key_features: ["Cold pressed"],
  allowed_claims: [],
  image_path: "photo.jpg",
};
const check = (result: string, suggestion: string | null = null) => ({
  ad_id: 7,
  result,
  current: true,
  checked_at: "2026-12-28T00:00:00Z",
  checks: [{ module: "price", result, severity: null, message: "The price was read.", suggestion, evidence: null }],
  not_checked: [],
});

type Answer = Response | Record<string, unknown> | unknown[] | null;
let server: Record<string, Answer>;
let asked: { what: string; body: unknown }[];

const refuse = (status: number, message: string) =>
  Response.json({ error: { code: "refused", message, request_id: "req-1" } }, { status });
const bodyOf = (what: string) => asked.find((request) => request.what === what)?.body;

beforeEach(() => {
  asked = [];
  server = {
    "GET /render/spec": testSpec,
    "POST /render/preview": new Response("png"),
    "GET /users/me": { id: 1, email: "rina@example.com", display_name: "Rina", business_name: "Shonar Gram" },
    "GET /ai/backgrounds": {
      available: true,
      daily_limit: 5,
      moods: [
        { key: "calm", label: "Calm" },
        { key: "eid", label: "Eid" },
      ],
    },
    "GET /brands": { items: [brand], next_cursor: null },
    "GET /products": { items: [], next_cursor: null },
    "POST /products": product,
    "GET /products/3": product,
    "POST /products/3/image": {},
    "POST /products/3/ads": ad,
    "GET /ads/7": ad,
    "PATCH /ads/7": ad,
    "GET /ads/7/verification": check("verified"),
    "POST /ads/7/verify": check("verified"),
    "POST /ads/7/approve": { ...ad, approved: true },
    "GET /ads/7/download": new Response("png"),
  };
  let made = 0;
  URL.createObjectURL = vi.fn(() => `blob:${String(++made)}`);
  URL.revokeObjectURL = vi.fn();
  HTMLElement.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  localStorage.setItem("adbanao-guide-hidden", "1");
  vi.stubGlobal("fetch", async (input: Request | string, init?: RequestInit) => {
    const url = new URL(typeof input === "string" ? input : input.url, location.origin);
    const method = (typeof input === "string" ? init?.method : input.method) ?? "GET";
    const what = `${method} ${url.pathname.replace("/api/v1", "")}`;
    asked.push({ what, body: typeof init?.body === "string" ? JSON.parse(init.body) : null });
    const answer = what in server ? server[what] : refuse(404, "Not found");
    return answer instanceof Response ? answer.clone() : Response.json(answer);
  });
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  queryClient.clear();
  history.replaceState(null, "", "/");
});

async function openPage(search = "") {
  history.replaceState(null, "", `/create${search}`);
  render(
    <QueryClientProvider client={queryClient}>
      <Create />
    </QueryClientProvider>,
  );
  await waitFor(() => {
    expect(screen.getByTestId("brand-name")).toHaveValue("Shonar Gram");
  });
}
async function openAd() {
  await openPage("?ad=7");
  await screen.findByTestId("piece-headline");
}
const toast = () => screen.getByTestId("toast");
const press = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }));
const type = (testId: string, value: string) => fireEvent.change(screen.getByTestId(testId), { target: { value } });
const pickPhoto = () =>
  fireEvent.change(screen.getByTestId("photo-input"), {
    target: { files: [new File(["photo"], "oil.png", { type: "image/png" })] },
  });

describe("making an ad", () => {
  it("[UT-WEB-025] asks for the photo, the name and the price, one at a time", async () => {
    await openPage();
    press("Create my ad");
    expect(toast()).toHaveTextContent("Add a product photo first.");
    pickPhoto();
    press("Create my ad");
    expect(toast()).toHaveTextContent("Enter the product name.");
    expect(screen.getByTestId("product-name")).toHaveFocus();
    type("product-name", "Oil");
    press("Create my ad");
    expect(toast()).toHaveTextContent("Enter the price.");
    press("+ Add text");
    expect(toast()).toHaveTextContent("Create your ad first.");
    expect(asked.map(({ what }) => what)).not.toContain("POST /products");
  });

  it("[UT-WEB-025] makes the ad from what was typed, then checks, approves and downloads it", async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    await openPage();
    pickPhoto();
    type("product-name", " Mustard Oil ");
    type("product-price", "285");
    const features = screen.getByLabelText("Add a feature, then press Enter");
    for (const value of ["Pure", "Fresh"]) {
      fireEvent.change(features, { target: { value } });
      fireEvent.keyDown(features, { key: "Enter" });
    }
    fireEvent.keyDown(features, { key: "Backspace" }); // takes back the last one
    press("বাংলা");
    press("Create my ad");

    await screen.findByTestId("piece-headline");
    expect(bodyOf("POST /products")).toMatchObject({ name: "Mustard Oil", price: "285", key_features: ["Pure"] });
    expect(bodyOf("POST /products/3/ads")).toMatchObject({ size: "fb", language: "bn" });
    expect(location.search).toBe("?ad=7");
    expect(screen.getByTestId("ai-note")).toHaveTextContent("written by AI (Groq)");

    await waitFor(() => {
      expect(screen.getByTestId("approve")).toBeEnabled();
    });
    expect(screen.getByTestId("download")).toBeDisabled();
    fireEvent.click(screen.getByTestId("approve"));
    await waitFor(() => {
      expect(screen.getByTestId("download")).toBeEnabled();
    });
    fireEvent.click(screen.getByTestId("download"));
    await waitFor(() => {
      expect(toast()).toHaveTextContent("Downloaded to your device.");
    });
    expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe("mustard-oil-fb.png");
  });

  it("[UT-WEB-025] says why an ad could not be made, and keeps what was typed", async () => {
    server["POST /products"] = refuse(422, "The price is too high.");
    await openPage();
    pickPhoto();
    type("product-name", "Oil");
    type("product-price", "999999999");
    press("Create my ad");
    await waitFor(() => {
      expect(screen.getByTestId("save-state")).toHaveTextContent("Could not create the ad: The price is too high.");
    });
    expect(screen.getByTestId("product-name")).toHaveValue("Oil");
    expect(screen.queryByTestId("piece-headline")).toBeNull();
  });
});

describe("a saved ad", () => {
  it("[UT-WEB-025] opens as it was left: places, colours, added texts, background and post", async () => {
    server["GET /brands"] = { items: [{ ...brand, logo_path: "logo.png" }], next_cursor: null };
    server["GET /ads/7"] = {
      ...ad,
      background: "teal-wash",
      layout: {
        panel: false,
        bg_color: "#abcdef",
        headline: { x: 12, y: 20, hidden: true },
        price: { x: 5, y: 6, color: "#111111", fill: "#222222" },
        photo: { x: 0, y: 0, w: 50, h: 90, zoom: 2 },
        extras: [{ id: "a1", text: "Free delivery", x: 50, y: 90, w: 40, fs: 2.4, color: "#333333" }],
      },
      post: { texts: { facebook: "My own words" }, info: { delivery: "Dhaka only" } },
    };
    await openPage("?ad=7");
    expect(await screen.findByTestId("piece-ex_a1")).toHaveStyle({ left: "50%", top: "90%" });
    expect(screen.queryByTestId("piece-headline")).toBeNull();
    expect(screen.getByTestId("piece-price")).toHaveStyle({ left: "5%" });
    expect(screen.getByRole("img", { name: "Logo" })).toBeInTheDocument();
    expect(screen.getByLabelText("Colour of the ad")).toHaveValue("#abcdef");
    expect(document.querySelector('[data-b="0"]')).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("post-text")).toHaveValue("My own words");
    expect(screen.getByLabelText("Delivery")).toHaveValue("Dhaka only");
    expect(screen.getByLabelText("Unit")).toHaveValue("500 g");
  });

  it("[REG-045] keeps a hidden added text: saved, gone from the ad, and shown again after a reload", async () => {
    const added = { id: "a1", text: "Free delivery", x: 50, y: 90, w: 40, fs: 2.4 };
    server["GET /ads/7"] = { ...ad, layout: { extras: [added] } };
    await openPage("?ad=7");
    await screen.findByTestId("piece-ex_a1");
    press(/^Hide .*Free delivery/);
    expect(screen.queryByTestId("piece-ex_a1")).toBeNull();
    const saved = () => asked.filter(({ what }) => what === "PATCH /ads/7").at(-1)?.body as { layout: object };
    await waitFor(
      () => {
        expect(saved().layout).toMatchObject({ extras: [{ ...added, hidden: true }] });
      },
      { timeout: 3000 },
    );

    server["GET /ads/7"] = { ...ad, layout: saved().layout };
    cleanup();
    queryClient.clear();
    await openAd();
    expect(screen.queryByTestId("piece-ex_a1")).toBeNull();
    press(/^Show .*Free delivery/);
    expect(screen.getByTestId("piece-ex_a1")).toHaveTextContent("Free delivery");
    expect(screen.getByTestId("piece-ex_a1")).toHaveStyle({ left: "50%", top: "90%" });
  });

  it("[UT-WEB-025] says when it cannot be opened", async () => {
    server["GET /ads/7"] = refuse(404, "This ad does not exist.");
    await openPage("?ad=7");
    await waitFor(() => {
      expect(screen.getByTestId("save-state")).toHaveTextContent("Could not open this ad: This ad does not exist.");
    });
  });

  it("[UT-WEB-025] shows what is wrong and cannot be approved", async () => {
    server["POST /ads/7/verify"] = check("issue_found", "Create the ad again.");
    await openAd();
    await waitFor(() => {
      expect(screen.getByTestId("check-result")).toHaveAttribute("data-result", "issue_found");
    });
    const checks = within(screen.getByTestId("checks"));
    expect(checks.getByText("Price: problem found.")).toBeInTheDocument();
    expect(checks.getByText("Create the ad again.")).toBeInTheDocument();
    expect(screen.getByTestId("approve")).toBeDisabled();
  });

  it("[UT-WEB-025] shows every readability result, in Bangla when it passed", async () => {
    const row = { module: "quality", result: "verified", severity: null, suggestion: null, evidence: null };
    server["POST /ads/7/verify"] = {
      ...check("verified"),
      checks: [
        { ...row, rule: "text_contrast", message: "Contrast in English" },
        { ...row, rule: "text_size", message: "Size in English" },
        { ...row, rule: "safe_zone", result: "issue_found", message: "Zone in English" },
      ],
    };
    act(() => {
      setLang("bn");
    });
    await openAd();
    const checks = within(await screen.findByTestId("checks"));
    expect(checks.getAllByRole("listitem")).toHaveLength(3);
    expect(checks.getByText(/পেছনের রঙের ওপর লেখা স্পষ্ট দেখা যায়।/)).toBeInTheDocument();
    expect(checks.getByText(/অক্ষরগুলো যথেষ্ট বড়।/)).toBeInTheDocument();
    expect(checks.getByText("Zone in English")).toBeInTheDocument();
    act(() => {
      setLang("en");
    });
  });

  it("[UT-WEB-025] marks what stops the ad apart from advice, and leads to where it can be repaired", async () => {
    const row = { module: "quality", result: "issue_found", severity: null, suggestion: null, evidence: null };
    server["POST /ads/7/verify"] = {
      ...check("issue_found"),
      checks: [
        { ...row, rule: "text_contrast", message: "Too faint", blocking: true, fixable: true },
        { ...row, rule: "text_size", message: "Too small", blocking: false, fixable: false },
      ],
    };
    await openAd();
    expect((await screen.findByText("Too faint")).closest("li")).toHaveClass("stop");
    expect(screen.getByText("Too small").closest("li")).toHaveClass("warn");
    expect(screen.getByRole("link", { name: "Repair it on the ad's page" })).toHaveAttribute("href", "/ads/7");
  });

  it("[UT-WEB-025] finds a risky claim at once and takes it out when asked", async () => {
    await openAd();
    type("field-headline", "Number 1 oil");
    press("Fix it");
    expect(screen.getByTestId("field-headline")).toHaveValue("Oil");
    expect(screen.queryByRole("button", { name: "Fix it" })).toBeNull();
  });

  it("[UT-WEB-025] says when a change is not saved, and when a check, approval or download is refused", async () => {
    server["POST /ads/7/verify"] = refuse(503, "The checks are busy.");
    server["POST /ads/7/approve"] = refuse(409, "Check the ad first.");
    server["PATCH /ads/7"] = refuse(422, "The headline is too long.");
    await openAd();
    await waitFor(() => {
      expect(toast()).toHaveTextContent("Could not check the ad: The checks are busy. (request id req-1)");
    });
    await waitFor(() => {
      expect(screen.getByTestId("approve")).toBeEnabled();
    });
    fireEvent.click(screen.getByTestId("approve"));
    await waitFor(() => {
      expect(toast()).toHaveTextContent("Could not approve: Check the ad first.");
    });
    type("field-headline", "Too long");
    await waitFor(
      () => {
        expect(screen.getByTestId("save-state")).toHaveTextContent("Not saved: The headline is too long.");
      },
      { timeout: 3000 },
    );
  });

  it("[UT-WEB-025] refuses a download the server no longer allows", async () => {
    server["GET /ads/7"] = { ...ad, approved: true };
    server["GET /ads/7/download"] = refuse(409, "Approve the ad again.");
    await openAd();
    await waitFor(() => {
      expect(screen.getByTestId("download")).toBeEnabled();
    });
    fireEvent.click(screen.getByTestId("download"));
    await waitFor(() => {
      expect(toast()).toHaveTextContent("Could not download: Approve the ad again.");
    });
  });
});

describe("help from the AI", () => {
  it("[UT-WEB-025] writes one text again, and says when it cannot", async () => {
    server["POST /ads/7/rewrite"] = { ...ad, headline: "Oil from the village" };
    await openAd();
    press("Regenerate Headline");
    await waitFor(() => {
      expect(screen.getByTestId("field-headline")).toHaveValue("Oil from the village");
    });
    expect(bodyOf("POST /ads/7/rewrite")).toEqual({ field: "headline" });

    server["POST /ads/7/rewrite"] = refuse(429, "That was the last one for today.");
    press("Regenerate Button text");
    await waitFor(() => {
      expect(toast()).toHaveTextContent("That was the last one for today.");
    });
  });

  it("[UT-WEB-025] paints a background in the chosen mood, which can be taken back", async () => {
    server["POST /ads/7/ai-background"] = { ...ad, background: "ai:7:abc" };
    await openAd();
    press("Eid");
    press("Paint a background");
    await waitFor(() => {
      expect(toast()).toHaveTextContent("New background made by AI.");
    });
    expect(bodyOf("POST /ads/7/ai-background")).toEqual({ mood: "eid" });
    expect(document.querySelector('[data-b="-1"]')).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(screen.getByTestId("undo"));
    expect(document.querySelector('[data-b="-1"]')).toHaveAttribute("aria-pressed", "true");

    server["POST /ads/7/ai-background"] = refuse(429, "No more backgrounds today.");
    press("Paint a background");
    await waitFor(() => {
      expect(toast()).toHaveTextContent("No more backgrounds today.");
    });
  });
});

describe("the photo, the logo and the post", () => {
  it("[UT-WEB-025] shows the photo without its background only when the person keeps it", async () => {
    vi.mocked(removeBackground).mockResolvedValue(new Blob(["cut"]));
    await openPage();
    pickPhoto();
    const shown = () => screen.getByRole("img", { name: "Your product" }).getAttribute("src");
    const original = shown();
    press("Remove background");
    fireEvent.click(await screen.findByRole("button", { name: "Undo", hidden: false }));
    expect(shown()).toBe(original);
    press("Remove background");
    fireEvent.click(await screen.findByRole("button", { name: "Keep" }));
    expect(shown()).not.toBe(original);
    press("Undo remove background");
    expect(shown()).toBe(original);

    vi.mocked(removeBackground).mockRejectedValue(new Error("no memory"));
    press("Remove background");
    expect(await screen.findByText(/no memory.*Your photo is unchanged/)).toBeInTheDocument();
  });

  const cutProduct = { ...product, image_sha256: "abc", has_cutout: true, updated_at: "v2" };
  const cutAsked = () => asked.filter(({ what }) => what.endsWith("/cutout"));
  const shownPhoto = () => screen.getByRole("img", { name: "Your product" }).getAttribute("src");
  const keep = async () => {
    press("Remove background");
    fireEvent.click(await screen.findByRole("button", { name: "Keep" }));
  };
  const fillAndCreate = () => {
    type("product-name", "Oil");
    type("product-price", "285");
    press("Create my ad");
  };

  it("[REG-047] says what to do about a photo that is too small, and keeps the form", async () => {
    const tooSmall = { code: "too_small", message: "The image is 200x200.", request_id: "req-1" };
    server["POST /products/3/image"] = Response.json({ error: tooSmall }, { status: 422 });
    await openPage();
    pickPhoto();
    fillAndCreate();
    const words = /This photo is too small.*Send the original photo, not a screenshot/;
    await waitFor(() => {
      expect(screen.getByTestId("photo-note")).toHaveTextContent(words);
    });
    expect(screen.getByTestId("save-state")).toHaveTextContent(words);
    expect(toast()).toHaveTextContent("This photo is too small");
    expect(screen.getByTestId("product-name")).toHaveValue("Oil");
    expect(screen.getByTestId("product-price")).toHaveValue("285");
    expect(asked.map(({ what }) => what)).not.toContain("POST /products/3/ads");
    act(() => {
      setLang("bn");
    });
    expect(screen.getByTestId("photo-note")).toHaveTextContent("স্ক্রিনশট নয়, আসল ছবিটি দিন");
    act(() => {
      setLang("en");
    });
    pickPhoto(); // another photo: the words were about the old one
    expect(screen.getByTestId("photo-note")).toBeEmptyDOMElement();
  });

  it("[REG-047] makes the ad with a small photo and says that it may look blurry", async () => {
    server["POST /products/3/image"] = { product, warnings: [{ code: "low_resolution", message: "400x400." }] };
    await openPage();
    pickPhoto();
    fillAndCreate();
    await screen.findByTestId("piece-headline");
    expect(screen.getByTestId("photo-note")).toHaveTextContent(/blurry.*Send the original photo, not a screenshot/);
  });

  it("[REG-047] does not blame the photo for a refused logo, or a small photo for a later failure", async () => {
    const tooSmall = { code: "too_small", message: "The logo is 20x20.", request_id: "req-1" };
    server["POST /brands/2/logo"] = Response.json({ error: tooSmall }, { status: 422 });
    await openPage();
    pickPhoto();
    fireEvent.change(document.querySelector("#logoIn") as HTMLInputElement, {
      target: { files: [new File(["logo"], "logo.png", { type: "image/png" })] },
    });
    fillAndCreate();
    await waitFor(() => {
      expect(screen.getByTestId("save-state")).toHaveTextContent("Could not create the ad: The logo is 20x20.");
    });
    expect(screen.getByTestId("photo-note")).toBeEmptyDOMElement();

    server["POST /brands/2/logo"] = { brand };
    server["POST /products/3/image"] = { product, warnings: [{ code: "low_resolution", message: "400x400." }] };
    server["POST /products/3/ads"] = refuse(503, "The server is busy.");
    press("Create my ad");
    await waitFor(() => {
      expect(screen.getByTestId("save-state")).toHaveTextContent("Could not create the ad: The server is busy.");
    });
    expect(screen.getByTestId("photo-note")).toHaveTextContent(/blurry/);
  });

  it("[UT-WEB-025] makes the ad with the photo that was kept without its background", async () => {
    vi.mocked(removeBackground).mockResolvedValue(new Blob(["cut"]));
    server["POST /products/3/image"] = { product: { ...product, image_sha256: "abc" } };
    server["POST /products/3/cutout"] = cutProduct;
    server["POST /products/3/ads"] = { ...ad, cutout: true };
    await openPage();
    pickPhoto();
    await keep();
    fillAndCreate();
    await screen.findByTestId("piece-headline");
    const order = asked.map(({ what }) => what).filter((what) => what.startsWith("POST /products/3/"));
    expect(order).toEqual(["POST /products/3/image", "POST /products/3/cutout", "POST /products/3/ads"]);
    expect(bodyOf("POST /products/3/ads")).toMatchObject({ cutout: true });
    expect(shownPhoto()).toContain("/products/3/cutout?v=v2");
  });

  it("[UT-WEB-025] makes the ad with the original photo when the server refuses the cutout, and says so", async () => {
    vi.mocked(removeBackground).mockResolvedValue(new Blob(["cut"]));
    server["POST /products/3/image"] = { product: { ...product, image_sha256: "abc" } };
    server["POST /products/3/cutout"] = refuse(422, "No product was found in the photo.");
    await openPage();
    pickPhoto();
    await keep();
    fillAndCreate();
    await screen.findByTestId("piece-headline");
    expect(bodyOf("POST /products/3/ads")).not.toHaveProperty("cutout");
    expect(screen.getByTestId("cutout-message")).toHaveTextContent("No product was found in the photo.");
    expect(toast()).toHaveTextContent(/original photo/i);
  });

  it("[UT-WEB-025] takes the background out of a saved ad's photo, puts it back, and works it out only once", async () => {
    vi.mocked(removeBackground)
      .mockClear()
      .mockResolvedValue(new Blob(["cut"]));
    server["GET /products/3"] = { ...product, image_sha256: "abc" };
    server["GET /products/3/photo"] = new Response("the photo");
    server["POST /products/3/cutout"] = cutProduct;
    await openAd();
    const saved = () => asked.filter(({ what }) => what === "PATCH /ads/7").map(({ body }) => body);
    await keep();
    await waitFor(
      () => {
        expect(saved().at(-1)).toMatchObject({ cutout: true });
      },
      { timeout: 3000 },
    );
    expect(shownPhoto()).toContain("/products/3/cutout");
    press("Undo remove background");
    expect(shownPhoto()).toContain("/products/3/photo");
    await waitFor(
      () => {
        expect(saved().at(-1)).toMatchObject({ cutout: false });
      },
      { timeout: 3000 },
    );
    press("Remove background"); // kept on the server: shown again at once
    expect(shownPhoto()).toContain("/products/3/cutout");
    expect(removeBackground).toHaveBeenCalledTimes(1);
    expect(cutAsked()).toHaveLength(1);
  });

  it("[UT-WEB-025] keeps the photo of a saved ad when the cutout is refused", async () => {
    vi.mocked(removeBackground).mockResolvedValue(new Blob(["cut"]));
    server["GET /products/3"] = { ...product, image_sha256: "abc" };
    server["GET /products/3/photo"] = new Response("the photo");
    server["POST /products/3/cutout"] = refuse(409, "The photo was changed.");
    await openAd();
    const original = shownPhoto();
    await keep();
    await waitFor(() => {
      expect(screen.getByTestId("cutout-message")).toHaveTextContent("The photo was changed.");
    });
    expect(shownPhoto()).toBe(original);
    expect(screen.getByRole("button", { name: "Keep" })).toBeEnabled();
  });

  it("[UT-WEB-025] saves a logo for the brand, or says why not", async () => {
    server["POST /brands/2/logo"] = { brand };
    await openAd();
    const file = new File(["logo"], "logo.png", { type: "image/png" });
    const box = document.getElementById("logoIn") as HTMLElement;
    fireEvent.change(box, { target: { files: [file] } });
    await waitFor(() => {
      expect(asked.map(({ what }) => what)).toContain("POST /brands/2/logo");
      expect(screen.getByTestId("save-state")).toHaveTextContent(/saved/i);
    });
    server["POST /brands/2/logo"] = refuse(422, "This is not a picture.");
    fireEvent.change(box, { target: { files: [file] } });
    await waitFor(() => {
      expect(screen.getByTestId("save-state")).toHaveTextContent("Could not save the logo: This is not a picture.");
    });
  });

  it("[UT-WEB-025] copies the text for the chosen platform", async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(() => Promise.resolve());
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
    await openAd();
    press("WhatsApp");
    press("Copy text");
    await waitFor(() => {
      expect(toast()).toHaveTextContent("Copied.");
    });
    expect(writeText).toHaveBeenCalledWith(screen.getByTestId<HTMLTextAreaElement>("post-text").value);
    writeText.mockRejectedValue(new Error("not allowed"));
    press("Copy text");
    await waitFor(() => {
      expect(toast()).toHaveTextContent("Press Ctrl+C to copy.");
    });
  });

  it("[UT-WEB-025] keeps the language of an ad that is written, and says how to change it", async () => {
    await openAd();
    press("বাংলা");
    expect(toast()).toHaveTextContent("The language is chosen before the ad is written.");
    type("product-price", "300");
    expect(toast()).toHaveTextContent("Product details are saved when you press");
  });
});
