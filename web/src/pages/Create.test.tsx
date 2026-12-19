import { render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import createHtml from "@/legacy/pages/create.html?raw";
import { Create } from "./Create";

afterEach(() => vi.unstubAllGlobals());

describe("Create page in React", () => {
  it("keeps every data-testid of the old page, so the browser tests still find each part", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => {})),
    ); // never answers: the page stays signed-out
    const { container } = render(<Create />);
    const old = [...createHtml.matchAll(/data-testid="([^"]+)"/g)].map((m) => m[1]);
    expect(old.length).toBeGreaterThan(10);
    for (const id of old) expect(container.querySelector(`[data-testid="${id}"]`), id).not.toBeNull();
    // made by the old script at start: the colour sets and the word boxes
    for (const id of ["template-0", "template-4", "field-headline", "field-desc"])
      expect(container.querySelector(`[data-testid="${id}"]`), id).not.toBeNull();
  });

  it("starts at step 1 with Approve and Download off", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => {})),
    );
    const { container } = render(<Create />);
    expect(container.querySelector("#stepLine")?.textContent).toBe("Step 1 of 3 · Add your product");
    expect((container.querySelector('[data-testid="approve"]') as HTMLButtonElement).disabled).toBe(true);
    expect((container.querySelector('[data-testid="download"]') as HTMLButtonElement).disabled).toBe(true);
    expect(container.querySelector('[data-testid="approval-hint"]')?.textContent).toBe("Create your ad first.");
    expect(container.querySelector(".cv-empty")?.textContent).toContain("Add a photo to start");
  });
});
