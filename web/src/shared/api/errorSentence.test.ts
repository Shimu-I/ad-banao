import { expect, it } from "vitest";

import { ApiError } from "./client";
import { errorSentence } from "./errorSentence";

const say = (error: unknown) => errorSentence(error, "offline", "fallback");

const CASES: [string, unknown, string][] = [
  ["the server's own sentence", new ApiError("Too many tries.", 429, "rate_limited", null), "Too many tries."],
  ["a lost connection", new ApiError("Cannot reach", 0, "network_error", null), "offline"],
  ["a server fault", new ApiError("upstream down", 503, "unavailable", null), "fallback"],
  ["an answer without a sentence", new ApiError("Request failed (404).", 404, "error", null), "fallback"],
  ["a fault in the page", new Error("x is undefined"), "fallback"],
  [
    "the problems of a form",
    new ApiError("Check", 422, "validation_error", null, [
      { msg: "Value error, Too short." },
      { msg: "Too common." },
      {},
    ]),
    "Too short. Too common.",
  ],
  [
    "a form without named problems",
    new ApiError("Check the form.", 422, "validation_error", null, []),
    "Check the form.",
  ],
];

it("[UT-WEB-018] tells a person about each kind of failure in a sentence", () => {
  for (const [what, error, sentence] of CASES) expect(say(error), what).toBe(sentence);
});
