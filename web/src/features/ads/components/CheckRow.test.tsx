import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it } from "vitest";

import i18n from "@/shared/i18n";

import { CheckRow } from "./CheckRow";

const LATIN = /[A-Za-z]/;

beforeEach(() => i18n.changeLanguage("bn"));
afterEach(() => i18n.changeLanguage("en"));

it("shows what a check found in Bangla, and English only when the server is newer than the page", () => {
  const check = {
    module: "quality",
    rule: "text_size",
    result: "issue_found",
    severity: "warning",
    message: "The letters are small for a phone: headline.",
    suggestion: "Use fewer words or bigger letters.",
    evidence: null,
    blocking: false,
    fixable: false,
    code: "size_small",
    values: { pieces: ["headline"] },
  };
  const row = (code: string) => (
    <CheckRow check={{ ...check, code }} name="পড়ার সুবিধা" busy={false} disabled={false} onFix={() => undefined} />
  );
  const { rerender } = render(<ul>{row("size_small")}</ul>);
  expect(screen.getByRole("listitem").textContent).not.toMatch(LATIN);
  expect(screen.getByText(/শিরোনাম/)).not.toHaveAttribute("lang");

  rerender(<ul>{row("from_next_year")}</ul>);
  expect(screen.getByText(check.message)).toHaveAttribute("lang", "en");
});
