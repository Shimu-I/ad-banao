import { serverText } from "@/shared/i18n/serverWords";

import { ApiError } from "./client";

/**
 * What to tell a person about a failed call: the server's own sentence, or the problems it found in a form,
 * in the page's language.
 *
 * @param error - What was thrown.
 * @param offline - Said when the server could not be reached, in the page's own language.
 * @param fallback - Said when the failure has no sentence meant for people.
 */
export function errorSentence(error: unknown, offline: string, fallback: string): string {
  if (!(error instanceof ApiError)) return fallback;
  if (error.status === 0) return offline;
  if (Array.isArray(error.details)) {
    const problems = (error.details as { msg?: unknown; words?: unknown }[])
      .map(({ msg, words }) => (typeof msg === "string" ? serverText(msg.replace(/^Value error, /, ""), words) : ""))
      .filter(Boolean);
    if (problems.length) return problems.join(" ");
  }
  return error.status >= 500 || error.message.startsWith("Request failed (")
    ? fallback
    : serverText(error.message, error.words);
}

/** The names of the form fields that the server refused, such as "unit"; none when it refused for another reason. */
export function refusedFields(error: unknown): string[] {
  if (!(error instanceof ApiError) || !Array.isArray(error.details)) return [];
  return (error.details as { loc?: unknown }[]).flatMap(({ loc }) =>
    Array.isArray(loc) && loc.length > 1 ? [String(loc.at(-1))] : [],
  );
}
