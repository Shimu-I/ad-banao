import type { Answer } from "@/shared/testing/renderPage";

import type { ActivityEvent, Analytics, Overview, Report, UserContent, UserDetail, UserRow } from "../api";

const DAY_MS = 86_400_000;
/** A moment some days ago, as the API writes it. */
export const daysAgo = (days: number): string => new Date(Date.now() - days * DAY_MS).toISOString();

/** One line of the user list. */
export const RINA: UserRow = {
  id: 3,
  display_name: "Rina Akter",
  email: "rina@example.com",
  business_name: "Rina Foods",
  language: "bn",
  role: "user",
  is_active: true,
  is_demo: true,
  created_at: "2026-12-01T06:00:00Z",
  last_active: daysAgo(2),
  sign_ins: 12,
  brands: 1,
  products: 4,
  ads: 1500,
  suspended_at: null,
};

/** One line of the activity log. */
export const event = (id: number, event_type: string, more: Partial<ActivityEvent> = {}): ActivityEvent => ({
  id,
  created_at: daysAgo(0),
  event_type,
  detail: null,
  user: { id: 3, display_name: "Rina Akter", email: "rina@example.com", is_demo: true },
  actor: null,
  ...more,
});

/** The same user on their own page. */
export const RINA_DETAIL: UserDetail = {
  ...RINA,
  phone: null,
  open_sessions: 2,
  has_secret_word: false,
  suspended_reason: null,
  usage: [
    { event_type: "ad_created", count: 6 },
    { event_type: "copy_generated", count: 3 },
  ],
  recent_events: [event(1, "ad_created", { detail: "Mango pickle" })],
};

/** The user after an admin suspended them. */
export const SUSPENDED: UserDetail = {
  ...RINA_DETAIL,
  is_active: false,
  suspended_at: "2026-12-20T06:00:00Z",
  suspended_reason: "Misleading ads",
};

/** What the user has made. */
export const MADE: UserContent = {
  ads: [
    {
      id: 7,
      product_name: "Mango pickle",
      headline: "Fresh and tangy",
      language: "en",
      status: "approved",
      approved: true,
      has_picture: true,
      created_at: "2026-12-20T10:00:00Z",
      updated_at: "2026-12-20T10:00:00Z",
    },
  ],
  products: [
    {
      id: 3,
      name: "Mango pickle",
      brand_name: "Rina Foods",
      is_archived: false,
      has_photo: false,
      created_at: "2026-12-19T10:00:00Z",
    },
  ],
  brands: [{ id: 1, name: "Rina Foods", is_archived: true, has_logo: true, created_at: "2026-12-18T10:00:00Z" }],
  ad_total: 120,
  product_total: 1,
  brand_total: 1,
};

/** The numbers of a week. */
export const WEEK: Overview = {
  start: "2026-12-14",
  end: "2026-12-20",
  total_users: { value: 10, previous: 8, change_pct: 25 },
  new_signups: { value: 2, previous: 4, change_pct: -50 },
  active_users: { value: 5, previous: 5, change_pct: 0 },
  sign_ins: { value: 9, previous: 0, change_pct: null },
  ads_created: { value: 6, previous: 3, change_pct: 100 },
  signups_per_day: [14, 15, 16, 17, 18, 19, 20].map((day) => ({
    date: `2026-12-${String(day)}`,
    count: day === 16 ? 2 : 0,
  })),
  active_per_day: [{ date: "2026-12-20", count: 0 }],
  top_users: [
    { user: { id: 3, display_name: "Rina Akter", email: "rina@example.com", is_demo: true }, sign_ins: 5, actions: 11 },
  ],
};

/** How the app was used. */
export const USE: Analytics = {
  start: "2026-12-14",
  end: "2026-12-20",
  total_users: 10,
  active_accounts: 9,
  suspended_accounts: 1,
  admins: 1,
  total_ads: 24,
  ads_in_period: 6,
  creators: 4,
  users_without_ads: 6,
  avg_ads_per_creator: 6,
  dau: 2,
  wau: 5,
  mau: 8,
  new_active: 1,
  returning_active: 4,
  levels: { power: 1, regular: 3, signed_in_only: 1, inactive: 5 },
  ads_per_day: [{ date: "2026-12-20", count: 6 }],
  feature_use: [
    { event_type: "ad_created", count: 6 },
    { event_type: "copy_generated", count: 3 },
  ],
  by_hour: Array.from({ length: 24 }, (_, hour) => ({ hour, count: hour === 4 ? 7 : 0 })),
  top_creators: [{ user: { id: 3, display_name: "Rina Akter", email: "rina@example.com", is_demo: true }, ads: 4 }],
};

/** A problem someone reported. */
export const REPORT: Report = {
  id: 7,
  user_id: 3,
  email: "rina@example.com",
  display_name: "Rina Akter",
  message: "Download does nothing <b>x</b>",
  page: "create",
  status: "open",
  reply: null,
  created_at: daysAgo(1),
  resolved_at: null,
};

/** One numbered page of a list. */
export const numbered = (items: object[], total = items.length, page = 1): Answer => [
  200,
  { items, total, page, per_page: 25 },
];

/** The queries sent to one path so far; call it after `fakeApi`. */
export function watchQueries(path: string): Record<string, string>[] {
  const asked: Record<string, string>[] = [];
  const answer = globalThis.fetch;
  globalThis.fetch = (request) => {
    const url = new URL((request as Request).url);
    if (url.pathname === `/api/v1${path}`) asked.push(Object.fromEntries(url.searchParams));
    return answer(request);
  };
  return asked;
}
