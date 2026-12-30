import { describe, expect, it } from "vitest";
import { readServerError, serverMessage } from "./apiError";

describe("the API's error body", () => {
  it("[UT-WEB-002] reads code, message, details and request id of a 422", () => {
    const issues = [{ code: "missing_price" }];
    const body = { error: { code: "not_ready", message: "Add a price.", details: { issues }, request_id: "rq-1" } };
    expect(readServerError(body)).toEqual({
      code: "not_ready",
      message: "Add a price.",
      details: { issues },
      requestId: "rq-1",
    });
  });

  it("[UT-WEB-002] gives nulls for anything that is not the API's error", () => {
    const nothing = { code: null, message: null, details: null, requestId: null };
    for (const body of [null, undefined, "Bad gateway", {}, { error: "x" }, { error: null }]) {
      expect(readServerError(body)).toEqual(nothing);
    }
  });

  it("[UT-WEB-002] falls back when the answer is not JSON", async () => {
    expect(await serverMessage(new Response("<html>", { status: 502 }), "Try again.")).toBe("Try again.");
  });

  it("[UT-WEB-002] says a schema refusal in the page's own words", async () => {
    const body = { error: { code: "validation_error", message: "Not valid.", details: [], request_id: "rq-2" } };
    expect(await serverMessage(Response.json(body, { status: 422 }), "Write a little more.")).toBe(
      "Write a little more.",
    );
  });
});
