/** axe on the pages of the app itself, in both languages (SEC-A11Y-001). */
import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";

import { ErrorScreen } from "./ErrorScreen";
import { NotFound } from "./Layout";

afterEach(() => {
  setLang("en");
});

const PAGES = { "not found": <NotFound />, "something failed": <ErrorScreen error={new Error("x")} /> };

describe("the pages of the app itself for everyone", () => {
  it.each(Object.entries(PAGES))("[SEC-A11Y-001] %s has no accessibility problems", async (_name, page) => {
    render(page);
    expect(await accessibilityProblems()).toEqual([]);
    act(() => {
      setLang("bn");
    });
    expect(await accessibilityProblems()).toEqual([]);
  });
});
