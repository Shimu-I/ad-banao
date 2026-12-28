import { useLocation, useRouter } from "@tanstack/react-router";
import { useMemo } from "react";

import type { operations } from "@/shared/api/schema";

type Query<Operation extends "list_users" | "list_activity"> = NonNullable<
  operations[Operation]["parameters"]["query"]
>;

/** The stretches of time the admin pages can show. */
export const PERIODS = ["today", "7d", "30d", "custom"] as const;

/** The days the numbers of a page cover; `start` and `end` belong to "custom". */
export interface PeriodChoice {
  period: (typeof PERIODS)[number] | "all";
  start?: string;
  end?: string;
}

/** Which users to list, and in which order. */
export type UserFilters = Required<Pick<Query<"list_users">, "status" | "role" | "language" | "direction">> & {
  q: string;
  sort: string;
  page: number;
};

/** Which lines of the activity log to list. */
export type ActivityFilters = PeriodChoice & { group: NonNullable<Query<"list_activity">["group"]> } & {
  user_id?: number;
  page: number;
};

/** The columns the user list can be sorted by. */
export const SORTS = ["name", "joined", "last_active", "sign_ins", "products", "ads"] as const;
/** What each filter can be; the first is what an address without it means. */
export const STATUSES = ["all", "active", "suspended"] as const;
export const ROLES = ["all", "user", "admin"] as const;
export const LANGUAGES = ["all", "en", "bn"] as const;
export const GROUPS = ["all", "signin", "content", "account", "admin"] as const;

/** The most days one period may have, as in the API. */
export const MAX_DAYS = 366;
const DAY_MS = 86_400_000;
const MAX_PAGE = 100_000;

/** The value when it is one of the choices, else the first choice. */
function oneOf<Choice extends string>(choices: readonly [Choice, ...Choice[]], value: string | null): Choice {
  return choices.find((choice) => choice === value) ?? choices[0];
}

function wholeNumber(value: string | null): number | undefined {
  const number = Number(value);
  return Number.isSafeInteger(number) && number > 0 ? number : undefined;
}

/** Whether two days, such as "2026-12-01", make a period the API accepts. */
export function isRange(start: string, end: string): boolean {
  const days = (Date.parse(end) - Date.parse(start)) / DAY_MS + 1;
  return days >= 1 && days <= MAX_DAYS; // a missing day is NaN, which is neither
}

/** The period in an address; one that makes no sense becomes `usual`. */
export function periodOf(query: URLSearchParams, usual: PeriodChoice["period"]): PeriodChoice {
  const period = PERIODS.find((name) => name === query.get("period")) ?? usual;
  if (period !== "custom") return { period };
  const [start, end] = [query.get("start") ?? "", query.get("end") ?? ""];
  return isRange(start, end) ? { period, start, end } : { period: usual };
}

/** The filters of the user list in an address. */
export const userFiltersOf = (query: URLSearchParams): UserFilters => ({
  q: (query.get("q") ?? "").slice(0, 100),
  status: oneOf(STATUSES, query.get("status")),
  role: oneOf(ROLES, query.get("role")),
  language: oneOf(LANGUAGES, query.get("language")),
  sort: oneOf(["joined", ...SORTS], query.get("sort")),
  direction: oneOf(["desc", "asc"], query.get("direction")),
  page: Math.min(wholeNumber(query.get("page")) ?? 1, MAX_PAGE),
});

/** The filters of the activity log in an address. */
export const activityFiltersOf = (query: URLSearchParams): ActivityFilters => ({
  ...periodOf(query, "all"),
  group: oneOf(GROUPS, query.get("group")),
  user_id: wholeNumber(query.get("user_id")),
  page: Math.min(wholeNumber(query.get("page")) ?? 1, MAX_PAGE),
});

/** What an address leaves out, because it means the same without it. */
const USUAL: Readonly<Record<string, unknown>> = { sort: "joined", direction: "desc", page: 1 };

/** The address of an admin page with these filters: they are part of it, so Back, reload and a bookmark keep them. */
export function addressOf(page: string, filters: object = {}): string {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(filters) as [string, string | number | undefined][])
    if (value !== undefined && value !== "" && value !== "all" && value !== USUAL[name]) query.set(name, String(value));
  return `/next/admin${page && `/${page}`}${query.size ? `?${query.toString()}` : ""}`;
}

/** The part of the address after the question mark. */
export function useAddressQuery(): URLSearchParams {
  const text = useLocation({ select: ({ searchStr }) => searchStr });
  return useMemo(() => new URLSearchParams(text), [text]);
}

/** Opens an address; with `replace`, Back skips the one before, for changes such as each typed letter. */
export function useOpen(): (address: string, options?: { replace?: boolean }) => void {
  const { history } = useRouter();
  return (address, { replace = false } = {}) => {
    if (replace) history.replace(address);
    else history.push(address);
  };
}
