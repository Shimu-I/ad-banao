import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { testSpec } from "@/features/editor/testing/spec";
import { queryClient } from "@/shared/api/queryClient";
import { Create } from "../Create";
import { AUTOSAVE_DELAY } from "./editor";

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
  // the ad is 200 by 100 pixels on the screen, and every piece on it 40 by 20
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    return this.id === "canvas" ? new DOMRect(0, 0, 200, 100) : new DOMRect(0, 0, 40, 20);
  });
  history.replaceState(null, "", "/next/create?ad=7");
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
      saves.push(await request.json());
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
  it("moves a piece with the arrow keys, by 1 or with Shift by 10 percent", async () => {
    await openAd();
    fireEvent.keyDown(piece("price"), { key: "ArrowRight" });
    expect(left("price")).toBe(start.price.x + 1);
    fireEvent.keyDown(piece("price"), { key: "ArrowUp", shiftKey: true });
    expect(top("price")).toBe(start.price.y - 10);
  });

  it("goes back and forward with the keyboard; a held arrow key is one step", async () => {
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

  it("leaves Ctrl+Z in a text box to the box", async () => {
    await openAd();
    fireEvent.keyDown(piece("price"), { key: "ArrowRight" });
    expect(fireEvent.keyDown(screen.getByTestId("field-headline"), { key: "z", ctrlKey: true })).toBe(true);
    expect(left("price")).toBe(start.price.x + 1);
  });

  it("hides a piece with Delete and leaves the keyboard on its Show button", async () => {
    await openAd();
    fireEvent.keyDown(piece("tagline"), { key: "Delete" });
    expect(screen.queryByTestId("piece-tagline")).toBeNull();
    const show = screen.getByRole("button", { name: "Show Tagline" });
    expect(show).toHaveFocus();
    fireEvent.click(show);
    expect(piece("tagline")).toBeInTheDocument();
  });

  it("drags a piece as one step, cancels the approval and saves once after the pause", async () => {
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

  it("resizes with a corner", async () => {
    await openAd();
    fireEvent.keyDown(piece("headline"), { key: "Enter" });
    const corner = piece("headline").querySelector('[data-c="br"]') as Element;
    fireEvent.pointerDown(corner, { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(corner, { clientX: 20, clientY: 0 });
    fireEvent.pointerUp(corner);
    expect(piece("headline").style.width).toBe(`${(start.headline.w ?? 0) * 1.5}%`);
  });

  it("does not take a trembling finger for a drag, and puts a piece back when the touch is taken away", async () => {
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

  it("keeps what was typed just before a drag that is interrupted", async () => {
    await openAd();
    fireEvent.change(screen.getByTestId("field-headline"), { target: { value: "Fresh oil" } });
    fireEvent.pointerDown(piece("price"), { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(piece("price"), { clientX: 50, clientY: 0 });
    fireEvent.pointerCancel(piece("price"));
    expect(screen.getByTestId("field-headline")).toHaveValue("Fresh oil");
  });

  it("gives the old words back on Escape, also to the server", async () => {
    await openAd();
    for (let tap = 0; tap < 2; tap++) {
      fireEvent.pointerDown(piece("headline"), { clientX: 0, clientY: 0 });
      fireEvent.pointerUp(piece("headline"));
    }
    const words = () => document.querySelector('[data-ed="headline"]') as HTMLElement;
    await waitFor(() => expect(words().contentEditable).toMatch(/plaintext-only|true/));
    words().textContent = "Wrong";
    fireEvent.input(words());
    await waitFor(() => expect(saves.at(-1)?.headline).toBe("Wrong"), { timeout: 3000 }); // a pause while typing
    fireEvent.keyDown(words(), { key: "Escape" });
    expect(words()).toHaveTextContent("Pure oil");
    await waitFor(() => expect(saves.at(-1)?.headline).toBe("Pure oil"), { timeout: 3000 });
  });

  it("saves the last change when the page is left before the pause is over", async () => {
    const page = await openAd();
    fireEvent.change(screen.getByTestId("field-headline"), { target: { value: "Fresh oil" } });
    page.unmount();
    await waitFor(() => expect(saves.map((save) => save.headline)).toEqual(["Fresh oil"]));
  });
});
