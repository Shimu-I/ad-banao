import { keepPreviousData, useInfiniteQuery, useMutation, useQuery } from "@tanstack/react-query";

import { API_BASE, client, unwrap } from "@/shared/api/client";
import { queryClient } from "@/shared/api/queryClient";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components, operations } from "@/shared/api/schema";

import type { ActivityFilters, PeriodChoice, UserFilters } from "./address";
import type { MessageForm } from "./schemas";

type Schemas = components["schemas"];

/** The numbers of the first page. */
export type Overview = Schemas["Overview"];
/** The numbers of the analytics page. */
export type Analytics = Schemas["Analytics"];
/** One line of the user list. */
export type UserRow = Schemas["AdminUserRow"];
/** One user with counts and recent activity. */
export type UserDetail = Schemas["AdminUserDetail"];
/** What a user has made. */
export type UserContent = Schemas["AdminUserContent"];
/** One line of the activity log. */
export type ActivityEvent = Schemas["EventRead"];
/** A problem someone reported. */
export type Report = Schemas["AdminReport"];
/** Which reports to list. */
export type ReportStatus = NonNullable<NonNullable<operations["list_reports"]["parameters"]["query"]>["status"]>;

/** The API takes every period; only the activity log has "all". */
type StatsPeriod = PeriodChoice & { period: Exclude<PeriodChoice["period"], "all"> };

const USERS = "/api/v1/admin/users";
const USER = "/api/v1/admin/users/{user_id}";
const PER_PAGE = 25;
const LIST_PAGE = 30;
/** The longest text the user search takes. */
const MAX_SEARCH = 100;

const key = (...parts: unknown[]) => [...queryKeys.admin.all, ...parts];
const at = (user_id: number) => ({ params: { path: { user_id } } });
const nextCursor = (page: { next_cursor: string | null }) => page.next_cursor ?? undefined;
/** After a change: the numbers, the lists and the log may all show it. */
const refresh = () => {
  // Not waited for: the caller's own message must come before a finished report leaves the page.
  void queryClient.invalidateQueries({ queryKey: queryKeys.admin.all });
};

/** Users, sign-ups, sign-ins and ads of a period, against the period before it. */
export const useOverview = (query: StatsPeriod) =>
  useQuery({
    queryKey: key("overview", query),
    queryFn: ({ signal }) => unwrap(client.GET("/api/v1/admin/overview", { params: { query }, signal })),
    placeholderData: keepPreviousData,
  });

/** How people use the app in a period. */
export const useAnalytics = (query: StatsPeriod) =>
  useQuery({
    queryKey: key("analytics", query),
    queryFn: ({ signal }) => unwrap(client.GET("/api/v1/admin/analytics", { params: { query }, signal })),
    placeholderData: keepPreviousData,
  });

/** One page of the user list. */
export const useUsers = (filters: UserFilters) =>
  useQuery({
    queryKey: key("users", filters),
    queryFn: ({ signal }) =>
      unwrap(client.GET(USERS, { params: { query: { ...filters, per_page: PER_PAGE } }, signal })),
    placeholderData: keepPreviousData,
  });

/** One user; none without an id. */
export const useUser = (id: number | undefined) =>
  useQuery({
    queryKey: key("user", id),
    queryFn: ({ signal }) => unwrap(client.GET(USER, { ...at(id ?? 0), signal })),
    enabled: id !== undefined,
  });

/** The brands, products and ads of one user, up to 100 of each. */
export const useUserContent = (id: number) =>
  useQuery({
    queryKey: key("user", id, "content"),
    queryFn: ({ signal }) => unwrap(client.GET(`${USER}/content`, { ...at(id), signal })),
  });

/** The address of the picture of any user's ad. */
export const adPictureUrl = (adId: number): string => `${API_BASE}/admin/ads/${String(adId)}/image`;

/** Suspends or reactivates a user, or gives or takes admin access. */
export const useUpdateUser = (id: number) =>
  useMutation({
    mutationFn: (body: Schemas["AdminUserUpdate"]) => unwrap(client.PATCH(USER, { ...at(id), body })),
    onSuccess: refresh,
  });

/** Ends every session of a user. */
export const useSignOutUser = (id: number) =>
  useMutation({ mutationFn: () => unwrap(client.POST(`${USER}/sign-out`, at(id))), onSuccess: refresh });

/** One page of the activity log. */
export const useActivity = (query: ActivityFilters) =>
  useQuery({
    queryKey: key("activity", query),
    queryFn: ({ signal }) =>
      unwrap(client.GET("/api/v1/admin/activity", { params: { query: { ...query, per_page: PER_PAGE } }, signal })),
    placeholderData: keepPreviousData,
  });

/** The users that match the filters, as a CSV file. */
export const exportUsers = ({ q, status, role, language }: UserFilters): Promise<Blob> =>
  unwrap(
    client.GET("/api/v1/admin/export/users.csv", {
      params: { query: { q, status, role, language } },
      parseAs: "blob",
    }),
  );

/** The lines of the activity log that match the filters, as a CSV file. */
export const exportActivity = ({ period, start, end, group, user_id }: ActivityFilters): Promise<Blob> =>
  unwrap(
    client.GET("/api/v1/admin/export/activity.csv", {
      params: { query: { period, start, end, group, user_id } },
      parseAs: "blob",
    }),
  );

/** The messages admins sent, newest first. */
export const useSentMessages = () =>
  useInfiniteQuery({
    queryKey: key("sent"),
    queryFn: ({ pageParam: cursor, signal }) =>
      unwrap(
        client.GET("/api/v1/admin/notifications/sent", { params: { query: { cursor, limit: LIST_PAGE } }, signal }),
      ),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
  });

/** Nobody has the address a message was for. */
export class UnknownEmailError extends Error {
  constructor() {
    super("No user has this email address");
    this.name = "UnknownEmailError";
  }
}

async function userIdOf(email: string): Promise<number> {
  const wanted = email.toLowerCase();
  const query = { q: wanted.slice(0, MAX_SEARCH), per_page: 100 };
  const { items } = await unwrap(client.GET(USERS, { params: { query } }));
  const found = items.find((user) => user.email.toLowerCase() === wanted);
  if (!found) throw new UnknownEmailError();
  return found.id;
}

/** Sends a message to one user or to everyone; an unknown address is an {@link UnknownEmailError}. */
export const useSendMessage = () =>
  useMutation({
    mutationFn: async ({ audience, email, title, body }: MessageForm) => {
      const user_id = audience === "one" ? await userIdOf(email) : null;
      return unwrap(client.POST("/api/v1/admin/notifications", { body: { user_id, title, body } }));
    },
    onSuccess: refresh,
  });

/** The problem reports, newest first, with the number of open ones. */
export const useReports = (status: ReportStatus) =>
  useInfiniteQuery({
    queryKey: key("reports", status),
    queryFn: ({ pageParam: cursor, signal }) =>
      unwrap(client.GET("/api/v1/admin/reports", { params: { query: { status, cursor, limit: LIST_PAGE } }, signal })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
    placeholderData: keepPreviousData,
  });

/** Closes a report; an answer reaches the person under their bell. */
export const useResolveReport = (report_id: number) =>
  useMutation({
    mutationFn: (reply: string) =>
      unwrap(
        client.POST("/api/v1/admin/reports/{report_id}/resolve", { params: { path: { report_id } }, body: { reply } }),
      ),
    onSuccess: refresh,
  });
