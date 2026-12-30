/** The one error body of the API: `{error: {code, message, details, request_id}}` (docs/04-api.md). */

export type ServerError = {
  /** The stable machine-readable reason, such as "not_verified"; null when the answer was not the API's. */
  code: string | null;
  message: string | null;
  /** Extra fields (such as `issues`), or the list of field problems of a "validation_error". */
  details: Record<string, unknown> | unknown[] | null;
  requestId: string | null;
};

const text = (value: unknown): string | null => (typeof value === "string" && value ? value : null);

/** Read the error of an answer's JSON; every field is null when the body is something else (a proxy's page). */
export function readServerError(body: unknown): ServerError {
  const error = (body as { error?: Record<string, unknown> } | null | undefined)?.error;
  const found = error && typeof error === "object" ? error : {};
  return {
    code: text(found.code),
    message: text(found.message),
    details: found.details && typeof found.details === "object" ? (found.details as ServerError["details"]) : null,
    requestId: text(found.request_id),
  };
}

/** The server's sentence for the person; null when it has none, or only says that a form did not fit its schema. */
export const sentenceFor = ({ code, message }: ServerError): string | null =>
  code === "validation_error" ? null : message;

/** The server's sentence from a refused answer, or `fallback` in the page's own words. */
export async function serverMessage(response: Response, fallback: string): Promise<string> {
  return sentenceFor(readServerError(await response.json().catch(() => null))) ?? fallback;
}
