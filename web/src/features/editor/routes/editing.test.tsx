import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { testSpec } from "../testing/spec";
import { queryClient } from "@/shared/api/queryClient";
import { Create } from "./Create";
import { percent } from "../model";
import { AUTOSAVE_DELAY } from "../session";

const ad = {
  id: 7,
  product_id: 3,
  headline: "Pure oil",
  tagline: "Fresh",
  cta: "Order",
  description: null,
  language: "en",
  size: "fb",
  template: "cream",
  background: null,
  layout: null,
  post: null,
  copy_source: "basic",
  approved: true,
  updated_at: "v1",
};
const product = {
  id: 3,
  brand_id: 2,
  name: "Oil",
  price: "285",
  currency: "BDT",
  key_features: [],
  allowed_claims: [],
};
const start = testSpec.archetypes[0].layouts.fb;

type Saved = { headline: string; layout: Record<string, Record<string, unknown>> };
let saves: Saved[];

beforeEach(() => {
  saves = [];
  URL.createObjectURL = vi.fn(() => "blob:preview");
  URL.revokeObjectURL = vi.fn();
  HTMLElement.prototype.setPointerCapture = vi.fn();
  HTMLElement.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  // the ad is 200 by 100 pixels on the screen, and every piece on it 40 by 20
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    return this.id === "canvas" ? new DOMRect(0, 0, 200, 100) : new DOMRect(0, 0, 40, 20);
  });
  history.replaceState(null, "", "/create?ad=7");
  localStorage.setItem("adbanao-guide-hidden", "1");
  const answers: Record<string, unknown> = {
    "/render/spec": testSpec,
    "/users/me": { id: 1, email: "rina@example.com", display_name: "Rina", role: "user" },
    "/ads/7": ad,
    "/products/3": product,
    "/brands": { items: [], next_cursor: null },
    "/ai/backgrounds": { available: false, daily_limit: 5, moods: [] },
  };
  vi.stubGlobal("fetch", async (input: Request | string, init?: RequestInit) => {
    const request = typeof input === "string" ? new Request(new URL(input, location.origin), init) : input;
    const path = new URL(request.url).pathname.replace("/api/v1", "");
    if (path === "/render/preview") return new Response("png");
    if (path === "/ads/7" && request.method === "PATCH") {
      saves.push((await request.json()) as Saved);
      return Response.json({ ...ad, approved: false, updated_at: "v2" });
    }
    return path in answers ? Response.json(answers[path]) : Response.json({}, { status: 404 });
  });
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  queryClient.clear();
  history.replaceState(null, "", "/");
});

async function openAd() {
  const page = render(
    <QueryClientProvider client={queryClient}>
      <Create />
    </QueryClientProvider>,
  );
  await screen.findByTestId("piece-headline");
  return page;
}
const piece = (name: string) => screen.getByTestId(`piece-${name}`);
const left = (name: string) => parseFloat(piece(name).style.left);
const top = (name: string) => parseFloat(piece(name).style.top);

describe("editing on the ad", () => {
  it("[UT-WEB-023] moves a piece with the arrow keys, by 1 or with Shift by 10 percent", async () => {
    await openAd();
    fireEvent.keyDown(piece("price"), { key: "ArrowRight" });
    expect(left("price")).toBe(start.price.x + 1);
    fireEvent.keyDown(piece("price"), { key: "ArrowUp", shiftKey: true });
    expect(top("price")).toBe(start.price.y - 10);
  });

  it("[UT-WEB-023] goes back and forward with the keyboard; a held arrow key is one step", async () => {
    await openAd();
    for (let i = 0; i < 5; i++) fireEvent.keyDown(piece("price"), { key: "ArrowRight" });
    fireEvent.keyUp(piece("price"), { key: "ArrowRight" });
    fireEvent.keyDown(document.body, { key: "z", ctrlKey: true });
    expect(left("price")).toBe(start.price.x);
    fireEvent.keyDown(document.body, { key: "y", ctrlKey: true });
    expect(left("price")).toBe(start.price.x + 5);
    fireEvent.keyDown(document.body, { key: "z", metaKey: true });
    fireEvent.keyDown(document.body, { key: "Z", metaKey: true, shiftKey: true });
    expect(left("price")).toBe(start.price.x + 5);
  });

  it("[UT-WEB-023] leaves Ctrl+Z in a text box to the box", async () => {
    await openAd();
    fireEvent.keyDown(piece("price"), { key: "ArrowRight" });
    expect(fireEvent.keyDown(screen.getByTestId("field-headline"), { key: "z", ctrlKey: true })).toBe(true);
    expect(left("price")).toBe(start.price.x + 1);
  });

  it("[UT-WEB-023] hides a piece with Delete and leaves the keyboard on its Show button", async () => {
    await openAd();
    fireEvent.keyDown(piece("tagline"), { key: "Delete" });
    expect(screen.queryByTestId("piece-tagline")).toBeNull();
    const show = screen.getByRole("button", { name: "Show Tagline" });
    expect(show).toHaveFocus();
    fireEvent.click(show);
    expect(piece("tagline")).toBeInTheDocument();
  });

  it("[UT-WEB-023] drags a piece as one step, cancels the approval and saves once after the pause", async () => {
    await openAd();
    expect(screen.getByTestId("approve")).toHaveTextContent("Approved");
    vi.useFakeTimers();
    fireEvent.pointerDown(piece("price"), { clientX: 0, clientY: 0 });
    for (const clientX of [10, 20, 30]) fireEvent.pointerMove(piece("price"), { clientX, clientY: 5 });
    await act(() => vi.advanceTimersByTimeAsync(AUTOSAVE_DELAY * 2));
    expect(saves).toHaveLength(0); // not while it is held
    fireEvent.pointerUp(piece("price"));
    expect([left("price"), top("price")]).toEqual([start.price.x + 15, start.price.y + 5]);
    expect(screen.getByTestId("approve")).toHaveTextContent("Approve");
    expect(screen.getByTestId("approve")).not.toHaveTextContent("Approved");

    await act(() => vi.advanceTimersByTimeAsync(AUTOSAVE_DELAY - 100));
    expect(saves).toHaveLength(0);
    await act(() => vi.advanceTimersByTimeAsync(200));
    expect(saves).toHaveLength(1);
    expect(saves[0].layout.price).toMatchObject({ x: start.price.x + 15 });

    fireEvent.click(screen.getByTestId("undo"));
    expect(left("price")).toBe(start.price.x);
    expect(screen.getByTestId("undo")).toBeDisabled();
  });

  it("[UT-WEB-023] resizes with a corner", async () => {
    await openAd();
    fireEvent.keyDown(piece("headline"), { key: "Enter" });
    const corner = piece("headline").querySelector('[data-c="br"]') as Element;
    fireEvent.pointerDown(corner, { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(corner, { clientX: 20, clientY: 0 });
    fireEvent.pointerUp(corner);
    expect(piece("headline").style.width).toBe(percent((start.headline.w ?? 0) * 1.5));
  });

  it("[UT-WEB-023] does not take a trembling finger for a drag, and puts a piece back when the touch is taken away", async () => {
    await openAd();
    fireEvent.pointerDown(piece("price"), { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(piece("price"), { clientX: 2, clientY: 0 });
    expect(left("price")).toBe(start.price.x);
    fireEvent.pointerMove(piece("price"), { clientX: 50, clientY: 0 });
    expect(left("price")).toBe(start.price.x + 25);
    fireEvent.pointerCancel(piece("price"));
    expect(left("price")).toBe(start.price.x);
    expect(screen.getByTestId("undo")).toBeDisabled();
  });

  it("[UT-WEB-023] keeps what was typed just before a drag that is interrupted", async () => {
    await openAd();
    fireEvent.change(screen.getByTestId("field-headline"), { target: { value: "Fresh oil" } });
    fireEvent.pointerDown(piece("price"), { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(piece("price"), { clientX: 50, clientY: 0 });
    fireEvent.pointerCancel(piece("price"));
    expect(screen.getByTestId("field-headline")).toHaveValue("Fresh oil");
  });

  it("[UT-WEB-023] gives the old words back on Escape, also to the server", async () => {
    await openAd();
    for (let tap = 0; tap < 2; tap++) {
      fireEvent.pointerDown(piece("headline"), { clientX: 0, clientY: 0 });
      fireEvent.pointerUp(piece("headline"));
    }
    const words = () => document.querySelector('[data-ed="headline"]') as HTMLElement;
    await waitFor(() => {
      expect(words().contentEditable).toMatch(/plaintext-only|true/);
    });
    words().textContent = "Wrong";
    fireEvent.input(words());
    await waitFor(
      () => {
        expect(saves.at(-1)?.headline).toBe("Wrong");
      },
      { timeout: 3000 },
    ); // a pause while typing
    fireEvent.keyDown(words(), { key: "Escape" });
    expect(words()).toHaveTextContent("Pure oil");
    await waitFor(
      () => {
        expect(saves.at(-1)?.headline).toBe("Pure oil");
      },
      { timeout: 3000 },
    );
  });

  it("[UT-WEB-023] saves the last change when the page is left before the pause is over", async () => {
    const page = await openAd();
    fireEvent.change(screen.getByTestId("field-headline"), { target: { value: "Fresh oil" } });
    page.unmount();
    await waitFor(() => {
      expect(saves.map((save) => save.headline)).toEqual(["Fresh oil"]);
    });
  });
});

describe("the guide on a first visit", () => {
  beforeEach(() => {
    localStorage.removeItem("adbanao-guide-hidden");
  });

  it("[UT-WEB-023] opens with the keyboard on Start, keeps Tab inside and closes with Escape", async () => {
    await openAd();
    const start = await screen.findByRole("button", { name: "Start" });
    expect(start).toHaveFocus();
    fireEvent.keyDown(start, { key: "Tab" });
    expect(screen.getByRole("checkbox", { name: /show this again/ })).toHaveFocus();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "How to start" })).toBeNull();
  });

  it("[UT-WEB-023] closes with a click outside, and stays away when the person asked for it", async () => {
    await openAd();
    fireEvent.click(await screen.findByRole("checkbox", { name: /show this again/ }));
    fireEvent.click(screen.getByRole("heading", { name: "How to start" }));
    expect(screen.getByRole("dialog", { name: "How to start" })).toBeInTheDocument();
    fireEvent.click(document.getElementById("guide") as HTMLElement);
    expect(screen.queryByRole("dialog", { name: "How to start" })).toBeNull();
    expect(localStorage.getItem("adbanao-guide-hidden")).toBe("1");
  });
});

describe("the cards beside the ad", () => {
  it("[UT-WEB-023] takes a photo that is dropped on the form", async () => {
    await openAd();
    const files = [new File(["photo"], "oil.png", { type: "image/png" })];
    fireEvent.drop(document.getElementById("drop") as HTMLElement, { dataTransfer: { files } });
    expect(screen.getByRole("img", { name: "Your product" })).toHaveAttribute("src", "blob:preview");
    expect(screen.getByTestId("approve")).not.toHaveTextContent("Approved");
  });

  it("[UT-WEB-023] changes colours, sizes, the photo and the background, each as one step", async () => {
    await openAd();
    fireEvent.click(screen.getByRole("button", { name: "Price" }));
    fireEvent.input(screen.getByLabelText("Text colour"), { target: { value: "#112233" } });
    fireEvent.input(screen.getByLabelText("Colour behind the text"), { target: { value: "#445566" } });
    fireEvent.input(screen.getByLabelText("Size", { selector: "input" }), { target: { value: "5" } });
    fireEvent.pointerUp(screen.getByLabelText("Size", { selector: "input" }));
    fireEvent.click(screen.getByRole("button", { name: "Photo" }));
    fireEvent.input(screen.getByLabelText("Zoom"), { target: { value: "2" } });
    fireEvent.input(screen.getByLabelText("Left / right"), { target: { value: "20" } });
    fireEvent.pointerUp(screen.getByLabelText("Zoom"));
    fireEvent.click(document.querySelector('[data-b="0"]') as HTMLElement);
    fireEvent.click(document.getElementById("panelTog") as HTMLElement);
    await waitFor(
      () => {
        expect(saves).toHaveLength(1);
      },
      { timeout: 3000 },
    );
    expect(saves[0]).toMatchObject({
      background: "teal-wash",
      layout: {
        panel: false,
        price: { color: "#112233", fill: "#445566", fs: 5 },
        photo: { zoom: 2, fx: 20 },
      },
    });
    for (let steps = 0; steps < 4; steps++) fireEvent.click(screen.getByTestId("undo"));
    expect(screen.getByTestId("undo")).toBeDisabled();
  });

  it("[UT-WEB-023] adds a text, ready to be typed over, and removes it again", async () => {
    await openAd();
    fireEvent.click(screen.getByRole("button", { name: "+ Add text" }));
    expect(screen.getByLabelText("Text", { selector: "input" })).toHaveFocus();
    fireEvent.change(screen.getByLabelText("Text", { selector: "input" }), { target: { value: "Free delivery" } });
    fireEvent.click(screen.getByRole("button", { name: "Delete Text: Free delivery" }));
    expect(screen.queryByText("Free delivery")).toBeNull();
  });

  it("[UT-WEB-023] writes the post again from the details", async () => {
    await openAd();
    const post = screen.getByTestId("post-text");
    const written = (post as HTMLTextAreaElement).value;
    fireEvent.change(post, { target: { value: "My own words" } });
    fireEvent.change(screen.getByLabelText("Delivery"), { target: { value: "Free in Dhaka" } });
    expect(post).toHaveValue("My own words"); // what the person wrote is kept
    fireEvent.click(screen.getByRole("button", { name: "Write it again from my details" }));
    expect((post as HTMLTextAreaElement).value).toContain("Free in Dhaka");
    expect((post as HTMLTextAreaElement).value).not.toBe(written);
  });
});
