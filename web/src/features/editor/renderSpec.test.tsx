import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { accessibilityProblems } from "@/shared/testing/axe";

import { drawPreview, type RenderSpec } from "./api";
import { MissingLettersNotice } from "./components/MissingLettersNotice";
import { RenderSpecGate } from "./components/RenderSpecGate";
import { testSpec } from "./testing/spec";

afterEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  queryClient.setDefaultOptions({ queries: { retry: 1, staleTime: 30_000 } });
});

const showGate = () =>
  render(
    <QueryClientProvider client={queryClient}>
      <RenderSpecGate>{(spec) => <p>{spec.version} is here</p>}</RenderSpecGate>
    </QueryClientProvider>,
  );

describe("the render spec", () => {
  it("[UT-WEB-022] opens the editor when it has arrived", async () => {
    vi.stubGlobal("fetch", async () => Response.json(testSpec));
    showGate();
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(await screen.findByText("test is here")).toBeInTheDocument();
  });

  it("[UT-WEB-022] says when it could not be loaded, and tries again on request", async () => {
    queryClient.setDefaultOptions({ queries: { retry: false } });
    const answers = [Response.json({}, { status: 503 }), Response.json(testSpec)];
    vi.stubGlobal("fetch", async () => answers.shift());
    showGate();

    const again = await screen.findByRole("button", { name: "Try again" });
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(again);

    expect(await screen.findByText("test is here")).toBeInTheDocument();
  });
});

describe("drawPreview", () => {
  it("[UT-WEB-022] sends the ad with its changes and gives back the picture", async () => {
    let sent: unknown;
    vi.stubGlobal("fetch", async (request: Request) => {
      sent = [request.method, new URL(request.url).pathname, await request.json()];
      return new Response("png", { headers: { "Content-Type": "image/png" } });
    });

    const picture = await drawPreview({ ad_id: 7, headline: "Fresh" });

    expect(sent).toEqual(["POST", "/api/v1/render/preview", { ad_id: 7, headline: "Fresh" }]);
    expect(await picture.text()).toBe("png");
  });
});

describe("the notice about missing letters", () => {
  const withBangla: RenderSpec = { ...testSpec, fonts: [{ family: "Noto Sans Bengali", languages: ["bn"] }] };

  it.each([
    ["a Bangla ad", testSpec, "bn", ["Pure oil"], true],
    ["Bangla words on an English ad", testSpec, "en", ["Pure oil", "খাঁটি"], true],
    ["an English ad with the taka sign", testSpec, "en", ["Only ৳285"], false],
    ["a renderer that has the letters", withBangla, "bn", ["খাঁটি"], false],
  ])("[UT-WEB-022] %s", (_, spec, language, words, shown) => {
    render(<MissingLettersNotice spec={spec} language={language} words={words} />);
    expect(screen.queryByText(/empty boxes/) !== null).toBe(shown);
  });
});
