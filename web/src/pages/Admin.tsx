import {
  Fragment,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
  type SyntheticEvent,
} from "react";

import { NotificationBell } from "@/components/NotificationBell";
import { readServerError, sentenceFor } from "@/shared/api/apiError";
import { go } from "@/shared/lib/nav";
import { usePageChrome } from "@/lib/usePageChrome";
import css from "@/legacy/pages/admin.css?raw";
import contentCss from "./adminContent.css?raw";
import analyticsCss from "./adminAnalytics.css?raw";
import userCss from "./adminUser.css?raw";
import notifyCss from "./adminNotify.css?raw";
import reportsCss from "./adminReports.css?raw";
import { AdminAnalytics, type AnalyticsData } from "./AdminAnalytics";
import { AdminContent } from "./AdminContent";
import { AdminIcons } from "./AdminIcons";
import { AdminNotify } from "./AdminNotify";
import { AdminReports } from "./AdminReports";
import { T } from "./adminCopy";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@500;600;700&family=Hind+Siliguri:wght@400;500;600;700&family=Noto+Serif+Bengali:wght@500;600;700&display=swap",
];

type Lang = "en" | "bn";
type Vars = Record<string, string>;
type View = "loading" | "denied" | "error" | "app";
type Period = "today" | "7d" | "30d" | "custom";

interface Person {
  id: number;
  display_name: string;
  is_demo?: boolean;
}
interface StatBlock {
  value: number;
  previous: number;
  change_pct: number | null;
}
interface Point {
  date: string;
  count: number;
}
interface Overview {
  start: string;
  end: string;
  total_users: StatBlock;
  new_signups: StatBlock;
  active_users: StatBlock;
  sign_ins: StatBlock;
  ads_created: StatBlock;
  signups_per_day: Point[];
  active_per_day: Point[];
  top_users: Array<{ user: Person; sign_ins: number; actions: number }>;
}
interface UserRow {
  id: number;
  display_name: string;
  email: string;
  role: string;
  is_demo: boolean;
  is_active: boolean;
  business_name: string | null;
  language: string;
  created_at: string;
  last_active: string | null;
  sign_ins: number;
  brands: number;
  products: number;
  ads: number;
  suspended_at?: string | null;
}
interface UserDetail extends UserRow {
  phone: string | null;
  open_sessions: number;
  has_secret_word?: boolean;
  suspended_reason?: string | null;
  usage?: Array<{ event_type: string; count: number }>;
  recent_events: EventRow[];
}
interface EventRow {
  event_type: string;
  detail?: string | null;
  created_at: string;
  user?: Person | null;
  actor?: Person | null;
}
interface Page<R> {
  items: R[];
  total: number;
  per_page: number;
  page: number;
}
interface Me {
  id: number;
  display_name: string;
  email: string;
  role: string;
}

class ApiFail extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

const API = (() => {
  const host =
    window.location.hostname && /^[\w.-]+$/.test(window.location.hostname) ? window.location.hostname : "localhost";
  const override = (window as unknown as { ADBANAO_API?: string }).ADBANAO_API;
  return (
    (override != null ? override : window.location.port === "5173" ? `http://${host}:8000` : "").replace(/\/$/, "") +
    "/api/v1"
  );
})();

function store(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function remember(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* storage unavailable */
  }
}

/** The saved look (or the computer's own), before the first paint. */
function readLook(): { theme: "light" | "dark"; lang: Lang } {
  let theme = store("adbanao-theme");
  const lang = store("adbanao-lang");
  if (theme !== "light" && theme !== "dark")
    theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  return { theme: theme as "light" | "dark", lang: lang === "bn" ? "bn" : "en" };
}

const qs = (o: Record<string, string | number | null | undefined>) =>
  Object.keys(o)
    .filter((k) => o[k] !== "" && o[k] != null && o[k] !== "all")
    .map((k) => encodeURIComponent(k) + "=" + encodeURIComponent(String(o[k])))
    .join("&");

const initial = (name?: string | null) => (name || "?").trim().charAt(0).toUpperCase() || "?";
const langName = (l: string) => (l === "bn" ? "বাংলা" : "English");

function Icon({ id, cls = "" }: { id: string; cls?: string }) {
  return (
    <svg className={("i " + cls).trim()} aria-hidden="true">
      <use href={"#" + id} />
    </svg>
  );
}
const Avatar = ({ name, big }: { name?: string | null; big?: boolean }) => (
  <span className={"av" + (big ? " big" : "")} aria-hidden="true">
    {initial(name)}
  </span>
);

const STATS: Array<
  [keyof Pick<Overview, "total_users" | "new_signups" | "active_users" | "sign_ins" | "ads_created">, string, string]
> = [
  ["total_users", "total", "i-users"],
  ["new_signups", "signups", "i-plus"],
  ["active_users", "active", "i-check"],
  ["sign_ins", "signins", "i-in"],
  ["ads_created", "ads", "i-mega"],
];
const COLS: Array<[string | null, string]> = [
  ["name", "h.name"],
  ["email", "h.email"],
  ["joined", "h.joined"],
  ["last_active", "h.last"],
  ["sign_ins", "h.signins"],
  ["products", "h.products"],
  ["ads", "h.ads"],
  [null, "h.status"],
];
const EV_ICON: Record<string, [string, string]> = {
  signup: ["i-plus", ""],
  login: ["i-in", ""],
  login_failed: ["i-warn", "bad"],
  login_blocked: ["i-ban", "bad"],
  rate_limited: ["i-ban", "bad"],
  logout: ["i-out", ""],
  password_changed: ["i-edit", "warn"],
  profile_updated: ["i-edit", "warn"],
  admin_login: ["i-shield", ""],
  admin_login_failed: ["i-warn", "bad"],
  admin_role_changed: ["i-shield", "warn"],
  admin_suspended: ["i-ban", "bad"],
  admin_reactivated: ["i-check", ""],
  admin_signed_out_user: ["i-out", "warn"],
};
const evIcon = (type: string): [string, string] =>
  EV_ICON[type] || (type.indexOf("archived") > 0 ? ["i-edit", "warn"] : ["i-bars", ""]);

interface ActionDef {
  body?: Record<string, unknown>;
  out?: boolean;
  k: string;
  toast: string;
  danger?: boolean;
  label: string;
}
const ACTIONS: Record<string, ActionDef> = {
  suspend: { body: { is_active: false }, k: "c.suspend", toast: "t.suspend", danger: true, label: "act.suspend" },
  react: { body: { is_active: true }, k: "c.react", toast: "t.react", label: "act.reactivate" },
  make: { body: { role: "admin" }, k: "c.make", toast: "t.make", label: "act.makeAdmin" },
  remove: { body: { role: "user" }, k: "c.remove", toast: "t.remove", danger: true, label: "act.removeAdmin" },
  out: { out: true, k: "c.out", toast: "t.out", label: "act.signout" },
};

const niceMax = (m: number) => {
  if (m <= 5) return 5;
  const p = Math.pow(10, Math.floor(Math.log10(m)));
  const f = m / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
};

type ChartKey = "signups" | "active" | "ads";

interface Ctx {
  t: (key: string, vars?: Vars) => string;
  nf: (n: number) => string;
  fmtDay: (iso: string, withYear?: boolean) => string;
  tipProps: (text: string) => Record<string, (ev: SyntheticEvent) => void>;
}

function Pager({ c, d, go }: { c: Ctx; d: Page<unknown> | null; go: (p: number) => void }) {
  if (!d) return null;
  const pages = Math.max(1, Math.ceil(d.total / d.per_page));
  const cur = d.page;
  const a = d.total ? (cur - 1) * d.per_page + 1 : 0;
  const b = Math.min(d.total, cur * d.per_page);
  const shown: number[] = [];
  for (let p = 1; p <= pages; p++) if (p === 1 || p === pages || Math.abs(p - cur) <= 1) shown.push(p);
  let last = 0;
  return (
    <>
      <span className="sum">{c.t("of", { a: c.nf(a), b: c.nf(b), t: c.nf(d.total) })}</span>
      <button type="button" disabled={cur <= 1} aria-label="Previous" onClick={() => go(cur - 1)}>
        ‹
      </button>
      {shown.map((p) => {
        const gap = p - last > 1;
        last = p;
        return (
          <Fragment key={p}>
            {gap && <span>…</span>}
            <button type="button" aria-current={p === cur ? "page" : undefined} onClick={() => go(p)}>
              {c.nf(p)}
            </button>
          </Fragment>
        );
      })}
      <button type="button" disabled={cur >= pages} aria-label="Next" onClick={() => go(cur + 1)}>
        ›
      </button>
    </>
  );
}

function ChartCard({
  c,
  id,
  k,
  mode,
  setMode,
  titleKey,
  iconId,
  points,
  kind,
}: {
  c: Ctx;
  id: string;
  k: ChartKey;
  mode: "chart" | "table";
  setMode: (k: ChartKey, m: "chart" | "table") => void;
  titleKey: string;
  iconId: string;
  points: Point[];
  kind: "bar" | "line";
}) {
  const box = useRef<HTMLElement>(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const w = box.current ? box.current.clientWidth : 0;
    if (w !== width) setWidth(w);
  });
  let body: ReactNode;
  if (!points.length) body = <div className="empty">{c.t("noData")}</div>;
  else if (mode === "table") {
    body = (
      <div className="table-scroll">
        <table className="mini-table">
          <thead>
            <tr>
              <th>{c.t("date")}</th>
              <th>{c.t("count")}</th>
            </tr>
          </thead>
          <tbody>
            {points.map((p) => (
              <tr key={p.date}>
                <td>{c.fmtDay(p.date, true)}</td>
                <td>{c.nf(p.count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  } else {
    const W = Math.max(300, Math.round(width - 32)) || 520,
      H = 250,
      L = 34,
      R = 8,
      Tp = 10,
      B = 28;
    const iw = W - L - R,
      ih = H - Tp - B;
    const max = niceMax(Math.max(...points.map((p) => p.count)));
    const y = (v: number) => Tp + ih - (v / max) * ih;
    const n = points.length,
      step = iw / n,
      every = Math.ceil(n / Math.max(2, Math.floor(iw / 62)));
    body = (
      <div className="svgbox">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={c.t(titleKey) + ": " + points.map((p) => c.fmtDay(p.date) + " " + p.count).join(", ")}
        >
          <g className="axis">
            {[0, 1, 2, 3, 4].map((i) => {
              const v = (max / 4) * i,
                yy = y(v);
              return (
                <Fragment key={i}>
                  <line className={i === 0 ? "baseline" : "gridline"} x1={L} x2={W - R} y1={yy} y2={yy} />
                  <text x={L - 6} y={yy + 4} textAnchor="end">
                    {c.nf(Math.round(v * 10) / 10)}
                  </text>
                </Fragment>
              );
            })}
            {points.map((p, idx) =>
              idx % every === 0 ? (
                <text key={idx} x={L + step * idx + step / 2} y={H - 8} textAnchor="middle">
                  {c.fmtDay(p.date)}
                </text>
              ) : null,
            )}
          </g>
          <g>
            {kind === "bar"
              ? points.map((p, idx) => {
                  const bw = Math.min(46, step * 0.62);
                  const cx = L + step * idx + step / 2,
                    top = y(p.count),
                    hgt = Tp + ih - top;
                  const r = Math.min(4, bw / 2, hgt);
                  return (
                    <g key={idx}>
                      <rect
                        className="hit"
                        x={L + step * idx}
                        y={Tp}
                        width={step}
                        height={ih}
                        tabIndex={0}
                        {...c.tipProps(c.fmtDay(p.date, true) + ": " + c.nf(p.count))}
                      />
                      {p.count > 0 && (
                        <path
                          className="mark"
                          d={`M${cx - bw / 2} ${Tp + ih}V${top + r}Q${cx - bw / 2} ${top} ${cx - bw / 2 + r} ${top}H${cx + bw / 2 - r}Q${cx + bw / 2} ${top} ${cx + bw / 2} ${top + r}V${Tp + ih}Z`}
                        />
                      )}
                    </g>
                  );
                })
              : (() => {
                  const pts = points.map((p, idx) => [L + step * idx + step / 2, y(p.count)]);
                  return (
                    <>
                      <polyline className="line" points={pts.map((q) => q[0] + "," + q[1]).join(" ")} />
                      {points.map((p, idx) => (
                        <Fragment key={idx}>
                          <circle
                            className="hit"
                            cx={pts[idx][0]}
                            cy={pts[idx][1]}
                            r={16}
                            tabIndex={0}
                            {...c.tipProps(c.fmtDay(p.date, true) + ": " + c.nf(p.count))}
                          />
                          <circle className="pt" cx={pts[idx][0]} cy={pts[idx][1]} r={4.5} />
                        </Fragment>
                      ))}
                    </>
                  );
                })()}
          </g>
        </svg>
      </div>
    );
  }
  return (
    <section className="card chart" id={id} ref={box}>
      <div className="chart-h">
        <h2>
          <Icon id={iconId} />
          {c.t(titleKey)}
        </h2>
        <div className="toggle" role="group" aria-label={c.t(titleKey)}>
          <button type="button" aria-pressed={mode === "chart"} onClick={() => setMode(k, "chart")}>
            {c.t("chart")}
          </button>
          <button type="button" aria-pressed={mode === "table"} onClick={() => setMode(k, "table")}>
            {c.t("table")}
          </button>
        </div>
      </div>
      {body}
    </section>
  );
}

export function Admin() {
  const [look] = useState(readLook);
  const [lang, setLang] = useState<Lang>(look.lang);
  const [theme, setTheme] = useState<"light" | "dark">(look.theme);
  const [view, setView] = useState<View>("loading");
  const [errMsg, setErrMsg] = useState("");
  const [me, setMe] = useState<Me | null>(null);
  const meRef = useRef<Me | null>(null);
  const [loadKey, setLoadKey] = useState(0);
  const [reloadKey, setReloadKey] = useState(0);

  const [period, setPeriod] = useState<Period>("7d");
  const [range, setRange] = useState({ start: "", end: "" });
  const today = new Date().toISOString().slice(0, 10);
  const weekAgo = new Date(Date.now() - 6 * 864e5).toISOString().slice(0, 10);
  const [dStart, setDStart] = useState(weekAgo);
  const [dEnd, setDEnd] = useState(today);

  const [overview, setOverview] = useState<Overview | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [chartMode, setChartMode] = useState<Record<ChartKey, "chart" | "table">>({
    signups: "chart",
    active: "chart",
    ads: "chart",
  });
  const [resizeTick, setResizeTick] = useState(0);

  const [users, setUsers] = useState({
    q: "",
    status: "all",
    role: "all",
    language: "all",
    sort: "joined",
    dir: "desc",
    page: 1,
    per: 25,
  });
  const [usersData, setUsersData] = useState<Page<UserRow> | null>(null);
  const [qInput, setQInput] = useState("");
  const [act, setAct] = useState({
    group: "all",
    scope: "period",
    page: 1,
    per: 25,
    userId: null as number | null,
    userName: "",
  });
  const [actData, setActData] = useState<Page<EventRow> | null>(null);

  const [tab, setTab] = useState<"users" | "activity">("users");
  const [navOn, setNavOn] = useState("dashboard");
  const [sideOpen, setSideOpen] = useState(false);
  const [whoOpen, setWhoOpen] = useState(false);

  const [detail, setDetail] = useState<UserDetail | null>(null);
  // the user page (#user/<id>) replaces the dashboard while it is open
  const [userId, setUserId] = useState<number | null>(null);
  const [userMissing, setUserMissing] = useState(false);
  const panelOpen = userId !== null;
  const panelIn = useRef<HTMLHeadingElement>(null);

  const [toastState, setToastState] = useState<{ msg: string; bad: boolean; shown: boolean }>({
    msg: "",
    bad: false,
    shown: false,
  });
  const toastTimer = useRef<number | undefined>(undefined);
  const tipRef = useRef<HTMLDivElement>(null);
  const tabsCard = useRef<HTMLElement>(null);

  const [confirmText, setConfirmText] = useState({ title: "", body: "", yes: "", danger: false, reason: false });
  const [reason, setReason] = useState("");
  const [confirmAsk, setConfirmAsk] = useState(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const confirmResolve = useRef<((ok: boolean) => void) | null>(null);

  const t = (key: string, vars?: Vars) => {
    let s = (T[lang] && T[lang][key]) || T.en[key] || key;
    if (vars) for (const k of Object.keys(vars)) s = s.split("{" + k + "}").join(vars[k]);
    return s;
  };
  const locale = lang === "bn" ? "bn-BD" : "en-GB";
  const nf = (n: number) => new Intl.NumberFormat(locale).format(n);
  const fmtDay = (iso: string, withYear?: boolean) => {
    const d = new Date(iso.length === 10 ? iso + "T00:00:00Z" : iso);
    return new Intl.DateTimeFormat(locale, {
      day: "numeric",
      month: "short",
      year: withYear ? "numeric" : undefined,
      timeZone: "UTC",
    }).format(d);
  };
  const fmtDate = (iso: string) =>
    new Intl.DateTimeFormat(locale, { day: "numeric", month: "short", year: "numeric" }).format(new Date(iso));
  const ago = (iso: string | null | undefined) => {
    if (!iso) return t("never");
    const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
    if (s < 60) return t("justNow");
    if (s < 3600) return t("mAgo", { n: nf(Math.floor(s / 60)) });
    if (s < 86400) return t("hAgo", { n: nf(Math.floor(s / 3600)) });
    if (s < 86400 * 7) return t("dAgo", { n: nf(Math.floor(s / 86400)) });
    return fmtDate(iso);
  };

  usePageChrome({
    title: lang === "bn" ? "অ্যাডবানাও অ্যাডমিন" : "AdBanao Admin",
    css: css + contentCss + notifyCss + reportsCss + analyticsCss + userCss,
    fonts: FONTS,
  });
  useLayoutEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);
  useLayoutEffect(() => {
    document.documentElement.setAttribute("lang", lang);
  }, [lang]);

  // ---- API ----
  async function api<T = unknown>(method: string, path: string, body?: unknown, raw?: boolean): Promise<T> {
    const opts: RequestInit = { method, credentials: "include", headers: {} };
    if (body !== undefined) {
      (opts.headers as Record<string, string>)["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    let res: Response;
    try {
      res = await fetch(API + path, opts);
    } catch {
      throw new ApiFail(t("offline"), 0);
    }
    if (raw && res.ok) return res as T;
    if (res.status === 204) return null as T;
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new ApiFail(sentenceFor(readServerError(data)) ?? t("t.fail"), res.status);
    }
    return data as T;
  }

  const toast = (msg: string, bad = false) => {
    setToastState({ msg, bad, shown: true });
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToastState((s) => ({ ...s, shown: false })), 3500);
  };

  const fail = (err: unknown) => {
    const e = err as ApiFail;
    if (e.status === 401 || (e.status === 403 && e.message === "Admin sign-in required.")) {
      go("/next/admin-login");
      return;
    }
    if (e.status === 403 && !meRef.current) {
      setView("denied");
      return;
    }
    if (viewRef.current !== "app") {
      setErrMsg(e.message);
      setView("error");
    } else toast(e.message || t("t.fail"), true);
  };
  const viewRef = useRef<View>("loading");
  viewRef.current = view;

  // ---- load: who am I, then the data ----
  useEffect(() => {
    api<Me>("GET", "/users/me")
      .then((m) => {
        meRef.current = m;
        setMe(m);
        setView(m.role !== "admin" ? "denied" : "app");
      })
      .catch(fail);
    // runs on first open and when "Try again" is pressed
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [loadKey]);

  const periodParams = (): Record<string, string> => {
    const p: Record<string, string> = { period };
    if (period === "custom") {
      p.start = range.start;
      p.end = range.end;
    }
    return p;
  };
  const periodReady = period !== "custom" || (!!range.start && !!range.end);

  useEffect(() => {
    if (view !== "app" || !periodReady) return;
    api<Overview>("GET", "/admin/overview?" + qs(periodParams()))
      .then((o) => setOverview(o))
      .catch(fail);
    api<AnalyticsData>("GET", "/admin/analytics?" + qs(periodParams()))
      .then((a) => setAnalytics(a))
      .catch(fail);
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [view, period, range, reloadKey]);

  useEffect(() => {
    if (view !== "app") return;
    const u = users;
    api<Page<UserRow>>(
      "GET",
      "/admin/users?" +
        qs({
          q: u.q.trim(),
          status: u.status,
          role: u.role,
          language: u.language,
          sort: u.sort,
          direction: u.dir,
          page: u.page,
          per_page: u.per,
        }),
    )
      .then((d) => setUsersData(d))
      .catch(fail);
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [view, users, reloadKey]);

  const activityQuery = (): Record<string, string | number | null> => {
    const q: Record<string, string | number | null> = { group: act.group, user_id: act.userId };
    if (act.scope === "all") q.period = "all";
    else Object.assign(q, periodParams());
    return q;
  };
  useEffect(() => {
    if (view !== "app" || (act.scope !== "all" && !periodReady)) return;
    api<Page<EventRow>>("GET", "/admin/activity?" + qs({ ...activityQuery(), page: act.page, per_page: act.per }))
      .then((d) => setActData(d))
      .catch(fail);
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [view, act, period, range]);

  // typing in the search box waits a moment before asking the server
  useEffect(() => {
    if (qInput === users.q) return;
    const id = window.setTimeout(() => setUsers((u) => ({ ...u, q: qInput, page: 1 })), 250);
    return () => window.clearTimeout(id);
  }, [qInput, users.q]);

  // ---- the left menu, the tabs and the address hash ----
  const route = useCallback(() => {
    const hash = (location.hash || "#dashboard").slice(1);
    const user = /^user\/(\d+)$/.exec(hash);
    if (user) {
      setUserId(+user[1]);
      setNavOn("users");
      setSideOpen(false);
      window.scrollTo?.(0, 0);
      return;
    }
    setUserId(null);
    setNavOn(hash);
    if (hash === "users" || hash === "activity") setTab(hash);
    window.scrollTo?.(0, 0);
    setSideOpen(false);
  }, []);
  const ready = view === "app" && !!overview && !!usersData && !!actData;
  useEffect(() => {
    if (ready) route();
  }, [ready, route]);
  useEffect(() => {
    window.addEventListener("hashchange", route);
    return () => window.removeEventListener("hashchange", route);
  }, [route]);

  useEffect(() => {
    let id: number | undefined;
    const onResize = () => {
      window.clearTimeout(id);
      id = window.setTimeout(() => setResizeTick((n) => n + 1), 150);
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  useEffect(() => {
    const click = (e: MouseEvent) => {
      if (!(e.target as Element).closest(".who")) setWhoOpen(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (panelOpen && !dialog.current?.open) closePanel();
      else setSideOpen(false);
    };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("click", click);
      document.removeEventListener("keydown", key);
    };
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [panelOpen]);

  // ---- the user page ----
  async function loadUser(id: number) {
    try {
      const d = await api<UserDetail>("GET", "/admin/users/" + id);
      setUserMissing(false);
      setDetail(d);
    } catch (e) {
      if ((e as ApiFail).status === 404) {
        setDetail(null);
        setUserMissing(true);
      } else fail(e);
    }
  }
  useEffect(() => {
    if (view !== "app" || userId === null) {
      setDetail(null);
      setUserMissing(false);
      return;
    }
    void loadUser(userId).then(() => panelIn.current?.focus());
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [view, userId]);
  function openPanel(id: number) {
    location.hash = "user/" + id;
  }
  function closePanel() {
    location.hash = "users";
  }

  // ---- the confirm box ----
  function askConfirm(
    title: string,
    body: string,
    yes: string,
    danger?: boolean,
    withReason?: boolean,
  ): Promise<boolean> {
    return new Promise((resolve) => {
      confirmResolve.current = resolve;
      setReason("");
      setConfirmText({ title, body, yes, danger: !!danger, reason: !!withReason });
      setConfirmAsk((n) => n + 1);
    });
  }
  useEffect(() => {
    if (!confirmAsk || !dialog.current) return;
    dialog.current.returnValue = "no";
    dialog.current.showModal();
  }, [confirmAsk]);

  function change(kind: string) {
    const a = ACTIONS[kind];
    const d = detail;
    if (!d) return;
    const withReason = kind === "suspend";
    void askConfirm(t(a.k + ".t"), t(a.k + ".b", { n: d.display_name }), t(a.label), a.danger, withReason).then(
      async (ok) => {
        if (!ok) return;
        try {
          const note = withReason ? reasonRef.current.trim() : "";
          if (a.out) await api("POST", "/admin/users/" + d.id + "/sign-out");
          else await api("PATCH", "/admin/users/" + d.id, note ? { ...a.body, reason: note } : a.body);
          toast(t(a.toast));
          setReloadKey((n) => n + 1);
          await loadUser(d.id);
        } catch (e) {
          toast((e as Error).message || t("t.fail"), true);
        }
      },
    );
  }
  const reasonRef = useRef("");
  reasonRef.current = reason;

  function download(path: string, name: string) {
    api<Response>("GET", path, undefined, true)
      .then((res) => res.blob())
      .then((blob: Blob) => {
        const a = document.createElement("a");
        const url = URL.createObjectURL(blob);
        a.href = url;
        a.download = name;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
        toast(t("t.dl"));
      })
      .catch((e: Error) => toast(e.message || t("t.fail"), true));
  }

  // ---- hover tips on the charts ----
  const tipProps = (text: string) => {
    const show = (ev: SyntheticEvent) => {
      const box = tipRef.current;
      if (!box) return;
      box.textContent = text;
      box.hidden = false;
      const r = (ev.currentTarget as Element).getBoundingClientRect();
      const cx = (ev as unknown as MouseEvent).clientX;
      const x = cx ? cx : r.left + r.width / 2;
      const w = box.offsetWidth;
      box.style.left = Math.max(8, Math.min(innerWidth - w - 8, x - w / 2)) + "px";
      box.style.top = Math.max(8, r.top - box.offsetHeight - 8) + "px";
    };
    const hide = () => {
      if (tipRef.current) tipRef.current.hidden = true;
    };
    return { onMouseMove: show, onMouseEnter: show, onMouseLeave: hide, onFocus: show, onBlur: hide };
  };

  // ---- pieces ----
  const setPeriodTo = (p: Period) => {
    setPeriod(p);
    if (p !== "custom") setAct((a) => ({ ...a, page: 1 }));
  };

  const ctx: Ctx = { t, nf, fmtDay, tipProps };
  const setMode = (k: ChartKey, m: "chart" | "table") => setChartMode((cur) => ({ ...cur, [k]: m }));
  void resizeTick; // a window resize re-draws the charts at the new width

  const statusEl = (u: UserRow) => (
    <span
      className={"status" + (u.is_active ? "" : " off")}
      data-testid="user-status"
      data-active={String(u.is_active)}
    >
      {t(u.is_active ? "s.active" : "s.suspended")}
    </span>
  );
  const feedItems = (list: EventRow[], withUser: boolean) =>
    list.map((e, i) => {
      const ic = evIcon(e.event_type);
      const who = e.user ? e.user.display_name : t("unknownUser");
      const what =
        t("e." + e.event_type) +
        (e.detail && e.event_type !== "login_failed" ? " — " + e.detail : "") +
        (e.actor ? " (" + t("by", { n: e.actor.display_name }) + ")" : "");
      return (
        <li key={i}>
          <span className={"ev " + ic[1]}>
            <Icon id={ic[0]} />
          </span>
          <div>
            {withUser ? <div className="who-l">{who}</div> : null}
            <div className="what">{what}</div>
          </div>
          <time dateTime={e.created_at} title={new Date(e.created_at).toLocaleString(locale)}>
            {ago(e.created_at)}
          </time>
        </li>
      );
    });

  const self = !!(me && detail && me.id === detail.id);
  const sortBy = (col: string) =>
    setUsers((u) => {
      if (u.sort === col) return { ...u, dir: u.dir === "asc" ? "desc" : "asc", page: 1 };
      return { ...u, sort: col, dir: col === "name" || col === "email" ? "asc" : "desc", page: 1 };
    });

  return (
    // The old pages sat in a wrapper like this one.
    <div style={{ display: "contents" }}>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <div className="shell">
        <div className="scrim" id="scrim" hidden={!sideOpen} onClick={() => setSideOpen(false)}></div>
        <aside className={sideOpen ? "side open" : "side"} id="side" aria-label="Admin menu">
          <a className="brand" href="/next/" aria-label="AdBanao home">
            <span className="logo" aria-hidden="true">
              a.
            </span>
            <span className="wm">AdBanao</span>
          </a>
          <nav className="nav">
            <a href="#dashboard" data-nav="dashboard" className={navOn === "dashboard" ? "on" : undefined}>
              <Icon id="i-home" />
              <span>{t("nav.dashboard")}</span>
            </a>
            <a href="#users" data-nav="users" className={navOn === "users" ? "on" : undefined}>
              <Icon id="i-users" />
              <span>{t("nav.users")}</span>
            </a>
            <a href="#activity" data-nav="activity" className={navOn === "activity" ? "on" : undefined}>
              <Icon id="i-clock" />
              <span>{t("nav.activity")}</span>
            </a>
            <a href="#analytics" data-nav="analytics" className={navOn === "analytics" ? "on" : undefined}>
              <Icon id="i-chart" />
              <span>{t("nav.analytics")}</span>
            </a>
            <a href="#notifications" data-nav="notifications" className={navOn === "notifications" ? "on" : undefined}>
              <Icon id="i-bell" />
              <span>{t("nav.notify")}</span>
            </a>
            <a href="#reports" data-nav="reports" className={navOn === "reports" ? "on" : undefined}>
              <Icon id="i-flag" />
              <span>{t("nav.reports")}</span>
            </a>
          </nav>
          <div className="side-card" aria-hidden="true">
            <svg viewBox="0 0 120 70" className="shop">
              <rect x="30" y="26" width="60" height="38" rx="3" fill="none" stroke="currentColor" strokeWidth="2.5" />
              <path d="M26 26h68l-5-14H31z" fill="currentColor" opacity=".85" />
              <rect x="50" y="40" width="20" height="24" rx="2" fill="none" stroke="currentColor" strokeWidth="2.5" />
            </svg>
            <b>{t("side.t")}</b>
            <small>{t("side.s")}</small>
          </div>
        </aside>

        <div className="content">
          <header className="top">
            <button
              className="icon-btn menu"
              id="menuBtn"
              type="button"
              aria-label="Menu"
              aria-controls="side"
              aria-expanded={sideOpen}
              onClick={() => setSideOpen(!sideOpen)}
            >
              <Icon id="i-menu" />
            </button>
            <a className="brand brand-m" href="/next/" aria-label="AdBanao home">
              <span className="logo" aria-hidden="true">
                a.
              </span>
              <span className="wm">AdBanao</span>
            </a>
            <div className="titles">
              <h1>{t("title")}</h1>
              <p>{t("subtitle")}</p>
            </div>
            <div className="tools">
              <button
                className="pill"
                id="langBtn"
                data-testid="lang-toggle"
                type="button"
                aria-label={lang === "bn" ? "ভাষা বদলান" : "Switch language"}
                onClick={() => {
                  const next: Lang = lang === "bn" ? "en" : "bn";
                  remember("adbanao-lang", next);
                  setLang(next);
                }}
              >
                <span data-l="en">EN</span>
                <span data-l="bn">বাংলা</span>
              </button>
              <button
                className="theme"
                id="themeBtn"
                type="button"
                role="switch"
                aria-checked={theme === "dark"}
                aria-label="Dark mode"
                onClick={() => {
                  const next = theme === "dark" ? "light" : "dark";
                  setTheme(next);
                  remember("adbanao-theme", next);
                }}
              >
                <Icon id="i-sun" cls="sun" />
                <span className="knob"></span>
                <Icon id="i-moon" cls="moon" />
              </button>
              <NotificationBell lang={lang} />
              <div className="who">
                <button
                  className="who-btn"
                  id="whoBtn"
                  type="button"
                  aria-haspopup="true"
                  aria-expanded={whoOpen}
                  onClick={() => setWhoOpen(!whoOpen)}
                >
                  <span className="av" id="whoAv">
                    {me ? initial(me.display_name) : "A"}
                  </span>
                  <span className="who-name" id="whoName">
                    {me ? me.display_name : "Admin"}
                  </span>
                  <Icon id="i-down" />
                </button>
                <div className="menu-pop" id="whoMenu" hidden={!whoOpen}>
                  <div className="who-mail" id="whoMail">
                    {me?.email}
                  </div>
                  <a href="/next/">{t("menu.home")}</a>
                  <button
                    type="button"
                    id="signOutBtn"
                    onClick={() => {
                      api("POST", "/auth/logout")
                        .catch(() => {})
                        .then(() => {
                          go("/next/admin-login");
                        });
                    }}
                  >
                    {t("menu.signout")}
                  </button>
                </div>
              </div>
            </div>
          </header>

          <main id="main" tabIndex={-1}>
            <section id="denied" className="card denied" hidden={view !== "denied"}>
              <Icon id="i-lock" cls="big" />
              <h2>{t("denied.t")}</h2>
              <p>{t("denied.d")}</p>
              <a className="btn" href="/next/">
                {t("menu.home")}
              </a>
            </section>
            <section id="error" className="card denied" hidden={view !== "error"} role="alert">
              <Icon id="i-warn" cls="big" />
              <h2>{t("err.t")}</h2>
              <p id="errMsg">{errMsg}</p>
              <button
                className="btn"
                type="button"
                id="retryBtn"
                onClick={() => {
                  setView("loading");
                  setLoadKey((n) => n + 1);
                }}
              >
                {t("retry")}
              </button>
            </section>

            <div id="app" hidden={view !== "app" || panelOpen}>
              <div
                className="bar"
                style={navOn === "notifications" || navOn === "reports" ? { display: "none" } : undefined}
              >
                <div className="seg" role="group" aria-label="Period" id="period">
                  <button
                    type="button"
                    data-p="today"
                    className={period === "today" ? "on" : undefined}
                    onClick={() => setPeriodTo("today")}
                  >
                    {t("p.today")}
                  </button>
                  <button
                    type="button"
                    data-p="7d"
                    className={period === "7d" ? "on" : undefined}
                    onClick={() => setPeriodTo("7d")}
                  >
                    {t("p.7d")}
                  </button>
                  <button
                    type="button"
                    data-p="30d"
                    className={period === "30d" ? "on" : undefined}
                    onClick={() => setPeriodTo("30d")}
                  >
                    {t("p.30d")}
                  </button>
                  <button
                    type="button"
                    data-p="custom"
                    className={period === "custom" ? "on" : undefined}
                    onClick={() => setPeriodTo("custom")}
                  >
                    <span>{t("p.custom")}</span>
                    <Icon id="i-cal" />
                  </button>
                </div>
                <div className="custom" id="customBox" hidden={period !== "custom"}>
                  <label>
                    <span>{t("from")}</span>
                    <input type="date" id="dStart" value={dStart} onChange={(e) => setDStart(e.target.value)} />
                  </label>
                  <label>
                    <span>{t("to")}</span>
                    <input type="date" id="dEnd" max={today} value={dEnd} onChange={(e) => setDEnd(e.target.value)} />
                  </label>
                  <button
                    type="button"
                    className="btn small"
                    id="applyCustom"
                    onClick={() => {
                      if (!dStart || !dEnd || dStart > dEnd) {
                        toast(
                          lang === "bn"
                            ? "সঠিক শুরু ও শেষ তারিখ দিন।"
                            : "Pick a start date that is not after the end date.",
                          true,
                        );
                        return;
                      }
                      setRange({ start: dStart, end: dEnd });
                    }}
                  >
                    {t("apply")}
                  </button>
                </div>
                <div className="dl">
                  <button
                    type="button"
                    className="btn"
                    id="dlUsers"
                    data-testid="export-users"
                    onClick={() =>
                      download(
                        "/admin/export/users.csv?" +
                          qs({ q: users.q.trim(), status: users.status, role: users.role, language: users.language }),
                        "adbanao-users.csv",
                      )
                    }
                  >
                    <Icon id="i-dl" />
                    <span>{t("dl.users")}</span>
                  </button>
                  <button
                    type="button"
                    className="btn"
                    id="dlActivity"
                    onClick={() =>
                      download("/admin/export/activity.csv?" + qs(activityQuery()), "adbanao-activity.csv")
                    }
                  >
                    <Icon id="i-dl" />
                    <span>{t("dl.activity")}</span>
                  </button>
                </div>
              </div>
              <p className="note" id="rangeNote" hidden={navOn === "notifications" || navOn === "reports"}>
                {overview ? t("range", { a: fmtDay(overview.start, true), b: fmtDay(overview.end, true) }) : ""}
              </p>

              <div id="pageDashboard" hidden={navOn !== "dashboard"}>
                <section className="stats" id="stats" aria-label="Summary">
                  {overview &&
                    STATS.map(([key, label, ic]) => {
                      const st = overview[key];
                      let detailNode: ReactNode;
                      if (st.change_pct === null)
                        detailNode = (
                          <>
                            <span className="chg flat">–</span>
                            <span className="vs">{t("noCompare")}</span>
                          </>
                        );
                      else {
                        const up = st.change_pct > 0,
                          flat = st.change_pct === 0;
                        detailNode = (
                          <>
                            <span className={"chg " + (flat ? "flat" : up ? "up" : "down")}>
                              {(flat ? "=" : up ? "↑" : "↓") + " " + nf(Math.abs(st.change_pct)) + "%"}
                            </span>
                            <span className="vs">{t("vs")}</span>
                          </>
                        );
                      }
                      return (
                        <article className="card stat" key={key}>
                          <div className="ic">
                            <Icon id={ic} />
                          </div>
                          <div className="n">{nf(st.value)}</div>
                          <div className="l">{t(label)}</div>
                          <div className="d">{detailNode}</div>
                        </article>
                      );
                    })}
                  {overview && analytics && (
                    <article className="card stat blocked" data-testid="stat-blocked">
                      <div className="ic">
                        <Icon id="i-ban" />
                      </div>
                      <div className="n">{nf(analytics.suspended_accounts)}</div>
                      <div className="l">{t("blocked")}</div>
                      <div className="d of">{t("blockedOf", { n: nf(analytics.total_users) })}</div>
                    </article>
                  )}
                </section>

                <div className="grid2">
                  {overview ? (
                    <ChartCard
                      c={ctx}
                      mode={chartMode.signups}
                      setMode={setMode}
                      id="cSignups"
                      k="signups"
                      titleKey="c.signups"
                      iconId="i-bars"
                      points={overview.signups_per_day}
                      kind="bar"
                    />
                  ) : (
                    <section className="card chart" id="cSignups"></section>
                  )}
                  {overview ? (
                    <ChartCard
                      c={ctx}
                      mode={chartMode.active}
                      setMode={setMode}
                      id="cActive"
                      k="active"
                      titleKey="c.active"
                      iconId="i-trend"
                      points={overview.active_per_day}
                      kind="line"
                    />
                  ) : (
                    <section className="card chart" id="cActive"></section>
                  )}
                  <section className="card topc" id="cTop">
                    {overview && (
                      <>
                        <h2>
                          <Icon id="i-trophy" />
                          {t("c.top")}
                        </h2>
                        {!overview.top_users.length ? (
                          <div className="empty">{t("noTop")}</div>
                        ) : (
                          <ol>
                            {overview.top_users.map((u, i) => (
                              <li key={i}>
                                <span className="rk">{nf(i + 1)}</span>
                                <Avatar name={u.user.display_name} />
                                <div>
                                  <b>{u.user.display_name}</b>
                                  <small>{t("topLine", { s: nf(u.sign_ins), a: nf(u.actions) })}</small>
                                </div>
                                {u.user.is_demo ? <span className="badge demo">{t("demo")}</span> : null}
                              </li>
                            ))}
                          </ol>
                        )}
                      </>
                    )}
                  </section>
                </div>
              </div>

              <AdminNotify api={api} t={t} toast={toast} ago={ago} active={navOn === "notifications"} />
              <AdminReports api={api} t={t} toast={toast} ago={ago} active={navOn === "reports"} />

              <div id="pageAnalytics" hidden={navOn !== "analytics"}>
                {analytics && (
                  <AdminAnalytics
                    a={analytics}
                    t={t}
                    nf={nf}
                    adsChart={
                      <ChartCard
                        c={ctx}
                        mode={chartMode.ads}
                        setMode={setMode}
                        id="cAds"
                        k="ads"
                        titleKey="an.adsDay"
                        iconId="i-mega"
                        points={analytics.ads_per_day}
                        kind="bar"
                      />
                    }
                  />
                )}
              </div>

              <section
                className="card tabs-card"
                id="tabsCard"
                ref={tabsCard}
                hidden={navOn !== "users" && navOn !== "activity"}
              >
                <div className="tabs" role="tablist" style={{ display: "none" }}>
                  <button
                    role="tab"
                    id="tabUsers"
                    aria-selected={tab === "users"}
                    aria-controls="paneUsers"
                    type="button"
                    onClick={() => setTab("users")}
                  >
                    <Icon id="i-users" />
                    <span>{t("nav.users")}</span>
                  </button>
                  <button
                    role="tab"
                    id="tabActivity"
                    aria-selected={tab === "activity"}
                    aria-controls="paneActivity"
                    type="button"
                    onClick={() => setTab("activity")}
                  >
                    <Icon id="i-clock" />
                    <span>{t("nav.activity")}</span>
                  </button>
                </div>

                <div id="paneUsers" role="tabpanel" aria-labelledby="tabUsers" hidden={tab !== "users"}>
                  <div className="filters">
                    <label className="search">
                      <Icon id="i-search" />
                      <input
                        type="search"
                        id="q"
                        data-testid="user-search"
                        placeholder={t("search")}
                        aria-label="Search users"
                        maxLength={100}
                        value={qInput}
                        onChange={(e) => setQInput(e.target.value)}
                      />
                    </label>
                    <select
                      id="fStatus"
                      aria-label="Status"
                      value={users.status}
                      onChange={(e) => setUsers({ ...users, status: e.target.value, page: 1 })}
                    >
                      <option value="all">{t("f.allStatus")}</option>
                      <option value="active">{t("s.active")}</option>
                      <option value="suspended">{t("s.suspended")}</option>
                    </select>
                    <select
                      id="fRole"
                      aria-label="Role"
                      value={users.role}
                      onChange={(e) => setUsers({ ...users, role: e.target.value, page: 1 })}
                    >
                      <option value="all">{t("f.allRoles")}</option>
                      <option value="user">{t("r.user")}</option>
                      <option value="admin">{t("r.admin")}</option>
                    </select>
                    <select
                      id="fLang"
                      aria-label="Language"
                      value={users.language}
                      onChange={(e) => setUsers({ ...users, language: e.target.value, page: 1 })}
                    >
                      <option value="all">{t("f.allLang")}</option>
                      <option value="en">English</option>
                      <option value="bn">বাংলা</option>
                    </select>
                    <span className="grow"></span>
                    <select
                      id="uPer"
                      aria-label="Rows per page"
                      value={users.per}
                      onChange={(e) => setUsers({ ...users, per: +e.target.value, page: 1 })}
                    >
                      <option>10</option>
                      <option>25</option>
                      <option>50</option>
                      <option>100</option>
                    </select>
                  </div>
                  <div className="table-wrap">
                    <table id="usersTable">
                      <thead>
                        <tr id="usersHead">
                          {COLS.map(([col, label]) => {
                            if (!col)
                              return (
                                <th scope="col" key={label}>
                                  {t(label)}
                                </th>
                              );
                            const active = users.sort === col;
                            return (
                              <th
                                scope="col"
                                key={label}
                                aria-sort={active ? (users.dir === "asc" ? "ascending" : "descending") : "none"}
                              >
                                <button type="button" onClick={() => sortBy(col)}>
                                  {t(label)}
                                  {active ? (users.dir === "asc" ? " ↑" : " ↓") : ""}
                                </button>
                              </th>
                            );
                          })}
                        </tr>
                      </thead>
                      <tbody id="usersBody">
                        {usersData && !usersData.items.length && (
                          <tr>
                            <td colSpan={COLS.length} className="empty">
                              {t("none")}
                            </td>
                          </tr>
                        )}
                        {usersData?.items.map((u) => {
                          const open = () => void openPanel(u.id);
                          return (
                            <tr
                              key={u.id}
                              data-testid="user-row"
                              data-email={u.email}
                              tabIndex={0}
                              onClick={open}
                              onKeyDown={(e: ReactKeyboardEvent) => {
                                if (e.key === "Enter" || e.key === " ") {
                                  e.preventDefault();
                                  open();
                                }
                              }}
                            >
                              <td>
                                <div className="cell-name">
                                  <Avatar name={u.display_name} />
                                  <span>{u.display_name}</span>
                                  {u.role === "admin" ? <span className="badge admin">{t("r.admin")}</span> : null}
                                  {u.is_demo ? <span className="badge demo">{t("demo")}</span> : null}
                                </div>
                              </td>
                              <td>{u.email}</td>
                              <td>{fmtDate(u.created_at)}</td>
                              <td>{ago(u.last_active)}</td>
                              <td>{nf(u.sign_ins)}</td>
                              <td>{nf(u.products)}</td>
                              <td>{nf(u.ads)}</td>
                              <td>{statusEl(u)}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="cards" id="usersCards">
                    {usersData && !usersData.items.length && <div className="empty">{t("none")}</div>}
                    {usersData?.items.map((u) => {
                      const open = () => void openPanel(u.id);
                      return (
                        <article
                          className="ucard"
                          data-testid="user-row"
                          data-email={u.email}
                          key={u.id}
                          tabIndex={0}
                          onClick={open}
                          onKeyDown={(e: ReactKeyboardEvent) => {
                            if (e.key === "Enter") open();
                          }}
                        >
                          <div className="row">
                            <div className="cell-name">
                              <Avatar name={u.display_name} />
                              <b>{u.display_name}</b>
                            </div>
                            {statusEl(u)}
                          </div>
                          <small>{u.email}</small>
                          <div className="row">
                            {u.role === "admin" ? <span className="badge admin">{t("r.admin")}</span> : <span></span>}
                            {u.is_demo ? (
                              <span className="badge demo">{t("demo")}</span>
                            ) : (
                              <small>{t("h.last") + ": " + ago(u.last_active)}</small>
                            )}
                          </div>
                          <div className="nums">
                            <div>
                              <b>{nf(u.sign_ins)}</b>
                              <span>{t("h.signins")}</span>
                            </div>
                            <div>
                              <b>{nf(u.brands)}</b>
                              <span>{t("h.brands")}</span>
                            </div>
                            <div>
                              <b>{nf(u.products)}</b>
                              <span>{t("h.products")}</span>
                            </div>
                            <div>
                              <b>{nf(u.ads)}</b>
                              <span>{t("h.ads")}</span>
                            </div>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                  <div className="pager" id="usersPager">
                    <Pager c={ctx} d={usersData} go={(p) => setUsers({ ...users, page: p })} />
                  </div>
                </div>

                <div id="paneActivity" role="tabpanel" aria-labelledby="tabActivity" hidden={tab !== "activity"}>
                  <div className="filters">
                    <select
                      id="aGroup"
                      aria-label="Event type"
                      value={act.group}
                      onChange={(e) => setAct({ ...act, group: e.target.value, page: 1 })}
                    >
                      <option value="all">{t("g.all")}</option>
                      <option value="signin">{t("g.signin")}</option>
                      <option value="content">{t("g.content")}</option>
                      <option value="account">{t("g.account")}</option>
                      <option value="admin">{t("g.admin")}</option>
                    </select>
                    <select
                      id="aPeriod"
                      aria-label="Time"
                      value={act.scope}
                      onChange={(e) => setAct({ ...act, scope: e.target.value, page: 1 })}
                    >
                      <option value="period">{t("a.period")}</option>
                      <option value="all">{t("a.all")}</option>
                    </select>
                    <span className="who-filter" id="aUserChip" hidden={!act.userId}>
                      {act.userId ? (
                        <span className="badge">
                          {t("viewing", { n: act.userName })}{" "}
                          <button
                            type="button"
                            aria-label={t("clear")}
                            style={{ background: "none", border: 0, padding: "0 2px" }}
                            onClick={() => setAct({ ...act, userId: null, page: 1 })}
                          >
                            ×
                          </button>
                        </span>
                      ) : null}
                    </span>
                    <span className="grow"></span>
                    <select
                      id="aPer"
                      aria-label="Rows per page"
                      value={act.per}
                      onChange={(e) => setAct({ ...act, per: +e.target.value, page: 1 })}
                    >
                      <option>10</option>
                      <option>25</option>
                      <option>50</option>
                      <option>100</option>
                    </select>
                  </div>
                  <ul className="feed" id="feed">
                    {actData && !actData.items.length && <li className="empty">{t("noEvents")}</li>}
                    {actData && feedItems(actData.items, true)}
                  </ul>
                  <div className="pager" id="actPager">
                    <Pager c={ctx} d={actData} go={(p) => setAct({ ...act, page: p })} />
                  </div>
                </div>
              </section>
            </div>
            {view === "app" && panelOpen && (
              <section className="upage" id="userPage" aria-labelledby="pName" data-testid="user-page">
                <button className="back" type="button" data-testid="panel-close" id="panelClose" onClick={closePanel}>
                  ‹ {t("u.back")}
                </button>
                {userMissing && (
                  <div className="card denied">
                    <h2 id="pName">{t("u.notFound")}</h2>
                  </div>
                )}
                {!userMissing && !detail && <p className="p-note">{t("p.loading")}</p>}
                {detail && (
                  <>
                    <header className="card u-head">
                      <span className="av big" aria-hidden="true">
                        {initial(detail.display_name)}
                      </span>
                      <div className="u-who">
                        <h2 id="pName" tabIndex={-1} ref={panelIn}>
                          {detail.display_name}
                        </h2>
                        <div className="p-mail">{detail.email}</div>
                        <div className="badges">
                          <span className={"badge " + (detail.is_active ? "ok" : "bad")}>
                            {t(detail.is_active ? "s.active" : "s.suspended")}
                          </span>
                          <span className={"badge" + (detail.role === "admin" ? " admin" : "")}>
                            {t("r." + detail.role)}
                          </span>
                          {detail.is_demo && <span className="badge demo">{t("demo")}</span>}
                          {self && <span className="badge">{t("you")}</span>}
                        </div>
                      </div>
                      <div className="u-actions" id="pActions">
                        <button
                          type="button"
                          className={"btn " + (detail.is_active ? "danger" : "primary")}
                          disabled={self && detail.is_active}
                          data-testid={detail.is_active ? "user-suspend" : "user-reactivate"}
                          onClick={() => change(detail.is_active ? "suspend" : "react")}
                        >
                          <Icon id={detail.is_active ? "i-ban" : "i-check"} />
                          {t(detail.is_active ? "act.suspend" : "act.reactivate")}
                        </button>
                        <button
                          type="button"
                          className="btn"
                          disabled={self}
                          onClick={() => change(detail.role === "admin" ? "remove" : "make")}
                        >
                          <Icon id="i-shield" />
                          {t(detail.role === "admin" ? "act.removeAdmin" : "act.makeAdmin")}
                        </button>
                        <button type="button" className="btn" onClick={() => change("out")}>
                          <Icon id="i-out" />
                          {t("act.signout")}
                        </button>
                      </div>
                      {self && <p className="p-note u-self">{t("selfNote")}</p>}
                    </header>

                    {!detail.is_active && (
                      <div className="u-banner" role="status">
                        <Icon id="i-ban" />
                        <span>
                          {t("u.suspendedBanner", {
                            d: detail.suspended_at ? fmtDate(detail.suspended_at) : "–",
                            r: detail.suspended_reason || t("p.noReason"),
                          })}
                        </span>
                      </div>
                    )}

                    <div className="u-nums">
                      {(
                        [
                          ["h.ads", nf(detail.ads)],
                          ["h.products", nf(detail.products)],
                          ["h.brands", nf(detail.brands)],
                          ["h.signins", nf(detail.sign_ins)],
                          ["p.joined", fmtDate(detail.created_at)],
                          ["p.last", ago(detail.last_active)],
                        ] as Array<[string, string]>
                      ).map(([k, v]) => (
                        <div className="card" key={k}>
                          <b>{v}</b>
                          <span>{t(k)}</span>
                        </div>
                      ))}
                    </div>

                    <div className="u-cols">
                      <section className="card">
                        <h3>{t("u.details")}</h3>
                        <dl className="facts" id="pFacts">
                          {(
                            [
                              ["p.business", detail.business_name || "–"],
                              ["p.phone", detail.phone || "–"],
                              ["p.language", langName(detail.language)],
                              ["p.joined", fmtDate(detail.created_at)],
                              ["p.sessions", nf(detail.open_sessions)],
                            ] as Array<[string, string]>
                          )
                            .concat(
                              detail.role === "admin"
                                ? [["p.secret", t(detail.has_secret_word ? "yes" : "no")] as [string, string]]
                                : [],
                            )
                            .map((r) => (
                              <Fragment key={r[0]}>
                                <dt>{t(r[0])}</dt>
                                <dd>{r[1]}</dd>
                              </Fragment>
                            ))}
                        </dl>
                      </section>
                      <section className="card">
                        <h3>{t("p.usage")}</h3>
                        {!(detail.usage && detail.usage.length) ? (
                          <p className="p-note">{t("p.noUsage")}</p>
                        ) : (
                          <ul className="an-bars" data-testid="user-usage">
                            {detail.usage.map((u) => (
                              <li key={u.event_type}>
                                <span>{t("f." + u.event_type)}</span>
                                <span className="track" aria-hidden="true">
                                  <span
                                    style={{
                                      width: (u.count * 100) / Math.max(1, ...detail.usage!.map((x) => x.count)) + "%",
                                    }}
                                  />
                                </span>
                                <b>{nf(u.count)}</b>
                              </li>
                            ))}
                          </ul>
                        )}
                      </section>
                    </div>

                    <div className="card u-made">
                      <AdminContent
                        key={detail.id}
                        userId={detail.id}
                        load={(path) => api<never>("GET", path)}
                        apiBase={API}
                        t={t}
                        ago={ago}
                        fmtDate={fmtDate}
                      />
                    </div>

                    <section className="card">
                      <h3>{t("p.recent")}</h3>
                      <ul className="feed small" id="pFeed">
                        {!detail.recent_events.length && <li className="empty">{t("noEvents")}</li>}
                        {feedItems(detail.recent_events, false)}
                      </ul>
                      <button
                        className="btn"
                        type="button"
                        id="pViewAll"
                        onClick={() => {
                          setAct({
                            ...act,
                            userId: detail.id,
                            userName: detail.display_name,
                            group: "all",
                            scope: "all",
                            page: 1,
                          });
                          location.hash = "activity";
                        }}
                      >
                        {t("p.viewall")}
                      </button>
                    </section>
                  </>
                )}
              </section>
            )}
          </main>
        </div>
      </div>

      <dialog
        id="confirm"
        aria-labelledby="cTitle"
        ref={dialog}
        onClose={() => confirmResolve.current?.(dialog.current?.returnValue === "yes")}
      >
        <form method="dialog">
          <h2 id="cTitle">{confirmText.title}</h2>
          <p id="cBody">{confirmText.body}</p>
          {confirmText.reason && (
            <label className="dlg-reason">
              <span>{t("c.suspend.reason")}</span>
              <textarea
                data-testid="suspend-reason"
                maxLength={300}
                rows={2}
                placeholder={t("c.suspend.ph")}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </label>
          )}
          <div className="dlg-actions">
            <button type="submit" className="btn" value="no">
              {t("cancel")}
            </button>
            <button
              type="submit"
              className={"btn " + (confirmText.danger ? "danger" : "primary")}
              id="cYes"
              data-testid="confirm-yes"
              value="yes"
            >
              {confirmText.yes}
            </button>
          </div>
        </form>
      </dialog>
      <div
        className={"toast" + (toastState.bad ? " bad" : "")}
        id="toast"
        data-testid="toast"
        role="status"
        aria-live="polite"
        hidden={!toastState.shown}
      >
        {toastState.msg}
      </div>
      <div className="tip" id="tip" hidden ref={tipRef}></div>

      <AdminIcons />
    </div>
  );
}
