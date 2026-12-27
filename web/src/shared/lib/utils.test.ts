import { describe, expect, it } from "vitest";

import { cn, TEXT_SIZES } from "./utils";

describe("cn", () => {
  it("joins class names and drops falsy ones", () => {
    expect(cn("a", false, undefined, "b")).toBe("a b");
  });

  it("lets a later Tailwind class win over an earlier one", () => {
    expect(cn("px-2", "px-4")).toBe("px-4");
  });
});

describe("cn with the design tokens", () => {
  it.each(TEXT_SIZES)("keeps the size text-%s next to a text colour", (size) => {
    expect(cn(`text-${size}`, "text-fg")).toBe(`text-${size} text-fg`);
  });

  it("lets a later token win over an earlier one of the same kind", () => {
    expect(cn("text-body", "text-lead")).toBe("text-lead");
    expect(cn("rounded-control", "rounded-card")).toBe("rounded-card");
    expect(cn("min-h-touch", "min-h-28")).toBe("min-h-28");
  });
});
