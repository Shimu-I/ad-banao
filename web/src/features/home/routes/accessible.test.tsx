/** axe on the two notices, in both languages (SEC-A11Y-001). */
import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";

import { Privacy } from "./Privacy";
import { Terms } from "./Terms";

afterEach(() => {
  setLang("en");
});

describe("the notices for everyone", () => {
  it.each(Object.entries({ Terms: <Terms />, Privacy: <Privacy /> }))(
    "[SEC-A11Y-001] %s has no accessibility problems",
    async (_name, page) => {
      render(page);
      expect(await accessibilityProblems()).toEqual([]);
      act(() => {
        setLang("bn");
      });
      expect(await accessibilityProblems()).toEqual([]);
    },
  );
});
