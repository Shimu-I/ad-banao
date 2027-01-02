import type { Check } from "./api";

/** The results the server gives. */
export type Result = "verified" | "issue_found" | "cannot_verify";
/** Red, amber and green: what stops the approval, what is advice, and what is fine. */
export type Level = "stop" | "advice" | "passed";

const RESULTS = new Set<string>(["verified", "issue_found", "cannot_verify"] satisfies Result[]);
const ORDER: Level[] = ["stop", "advice", "passed"];

/** A result this page does not know counts as "could not be checked", never as passed. */
export const known = (result: string): Result => (RESULTS.has(result) ? (result as Result) : "cannot_verify");

/** How much one result matters. */
export function levelOf({ result, blocking }: Pick<Check, "result" | "blocking">): Level {
  if (known(result) === "verified") return "passed";
  return blocking ? "stop" : "advice";
}

/** The results by category: the category with the worst result first, else in the order of the server. */
export function grouped(checks: Check[]): { module: string; checks: Check[] }[] {
  const modules = [...new Set(checks.map(({ module }) => module))];
  const groups = modules.map((module) => ({ module, checks: checks.filter((one) => one.module === module) }));
  const worst = (its: Check[]) => Math.min(...its.map((one) => ORDER.indexOf(levelOf(one))));
  return groups.sort((one, other) => worst(one.checks) - worst(other.checks));
}
