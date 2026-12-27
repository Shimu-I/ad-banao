import { QueryClientProvider } from "@tanstack/react-query";
import { render, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { testSpec } from "@/features/editor/testing/spec";
import createHtml from "@/legacy/pages/create.html?raw";
import { queryClient } from "@/shared/api/queryClient";
import { Create } from "./Create";

/** Shows the page as it is once the render spec has arrived and nothing else has. */
async function openPage() {
  vi.stubGlobal(
    "fetch",
    vi.fn((request: Request | string) =>
      typeof request === "object" && request.url.endsWith("/render/spec")
        ? Promise.resolve(Response.json(testSpec))
        : new Promise(() => {}),
    ),
  ); // never answers the rest: the page stays signed-out
  const { container } = render(
    <QueryClientProvider client={queryClient}>
      <Create />
    </QueryClientProvider>,
  );
  await waitFor(() => expect(container.querySelector("#cr")).not.toBeNull());
  return container;
}

afterEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
});

describe("Create page in React", () => {
  it("keeps every data-testid of the old page, so the browser tests still find each part", async () => {
    const container = await openPage();
    const old = [...createHtml.matchAll(/data-testid="([^"]+)"/g)].map((m) => m[1]);
    expect(old.length).toBeGreaterThan(10);
    for (const id of old) expect(container.querySelector(`[data-testid="${id}"]`), id).not.toBeNull();
    // made by the old script at start: the colour sets and the word boxes
    for (const id of ["template-0", "template-4", "field-headline", "field-desc"])
      expect(container.querySelector(`[data-testid="${id}"]`), id).not.toBeNull();
  });

  it("starts at step 1 with Approve and Download off", async () => {
    const container = await openPage();
    expect(container.querySelector("#stepLine")?.textContent).toBe("Step 1 of 3 · Add your product");
    expect((container.querySelector('[data-testid="approve"]') as HTMLButtonElement).disabled).toBe(true);
    expect((container.querySelector('[data-testid="download"]') as HTMLButtonElement).disabled).toBe(true);
    expect(container.querySelector('[data-testid="approval-hint"]')?.textContent).toBe("Create your ad first.");
    expect(container.querySelector(".cv-empty")?.textContent).toContain("Add a photo to start");
  });
});
