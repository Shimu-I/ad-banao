import { afterEach, beforeEach, expect, it } from "vitest";

import i18n from "@/shared/i18n";

import { ApiError } from "./client";
import { errorSentence } from "./errorSentence";

const LATIN = /[A-Za-z]/;

beforeEach(() => i18n.changeLanguage("bn"));
afterEach(() => i18n.changeLanguage("en"));

it("says a refusal and the problems of a form in Bangla", () => {
  const refused = new ApiError("Ad not found", 404, "not_found", null, null, { code: "missing.ad", values: {} });
  const form = new ApiError("Some of what was sent is not valid.", 422, "validation_error", null, [
    { msg: "Value error, name cannot be blank", words: { code: "form.name_blank", values: {} } },
    { msg: "Field required", words: { code: "invalid.missing", values: {} } },
  ]);

  expect(errorSentence(refused, "", "")).toBe("বিজ্ঞাপনটি পাওয়া যায়নি।");
  expect(errorSentence(form, "", "")).not.toMatch(LATIN);
});
