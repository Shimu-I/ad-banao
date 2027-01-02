import { afterEach, beforeEach, expect, it } from "vitest";

import i18n from "@/shared/i18n";

import { ApiError, detailOf, errorText } from "./adsApi";

const LATIN = /[A-Za-z]/;

beforeEach(() => i18n.changeLanguage("bn"));
afterEach(() => i18n.changeLanguage("en"));

it("says in the editor what a product still needs in Bangla", () => {
  const message = "The product is not ready for an ad.";
  const details = {
    issues: [
      { message: "The product has no name.", words: { code: "profile.missing_name", values: {} } },
      { message: "The product has no brand.", words: { code: "profile.no_brand", values: {} } },
    ],
  };
  const words = { code: "ad.product_not_ready", values: {} };

  const text = errorText(new ApiError(422, detailOf({ message, details, words })));

  expect(text).toContain("পণ্যের নাম নেই।");
  expect(text).not.toMatch(LATIN);
  expect(errorText(new ApiError(409, detailOf({ message, details: null, words })))).not.toMatch(LATIN);
});
