import { ApiError } from "./client";

/**
 * What to tell a person about a failed call: the server's own sentence, or the problems it found in a form.
 *
 * @param error - What was thrown.
 * @param offline - Said when the server could not be reached, in the page's own language.
 * @param fallback - Said when the failure has no sentence meant for people.
 */
export function errorSentence(error: unknown, offline: string, fallback: string): string {
  if (!(error instanceof ApiError)) return fallback;
  if (error.status === 0) return offline;
  if (Array.isArray(error.details)) {
    const problems = (error.details as { msg?: unknown }[])
      .map(({ msg }) => (typeof msg === "string" ? msg.replace(/^Value error, /, "") : ""))
      .filter(Boolean);
    if (problems.length) return problems.join(" ");
  }
  return error.status >= 500 || error.message.startsWith("Request failed (") ? fallback : error.message;
}
