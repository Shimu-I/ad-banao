import { useEffect, useLayoutEffect, useState } from "react";

import { AppHeader, type HeaderLabels, type HeaderUser } from "@/components/AppHeader";
import { go } from "@/shared/lib/nav";
import { ApiError, isSuspended, knownUser, logout, request, requireUser, type User } from "@/lib/auth";
import { usePageChrome } from "@/lib/usePageChrome";
import css from "@/legacy/pages/dashboard.css?raw";
import { EmailGate } from "@/components/EmailGate";
import { takeConfirmedNotice } from "@/lib/emailGate";
import { allPages, type Page } from "@/shared/api/pages";
import { I18N } from "./dashboardCopy";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&family=Hind+Siliguri:wght@400;500;600;700&family=Noto+Serif+Bengali:wght@500;600;700&display=swap",
];

type Lang = "en" | "bn";
type Tab = "ads" | "prods" | "brands";
type AdState = "dr" | "fix" | "ver" | "ok";

interface Ad {
  id: number;
  n: string;
  h: string;
  s: AdState;
  v: string;
  d: string;
}
interface Product {
  id: number;
  name: string;
  brand_id: number;
  price: string | number | null;
  currency: string;
  unit: string | null;
}
interface Brand {
  id: number;
  name: string;
  primary_colors?: string[];
  secondary_colors?: string[];
}
interface AdRow {
  id: number;
  product_name: string;
  headline?: string | null;
  status: string;
  updated_at: string;
  created_at: string;
}

const STATUS: Record<string, AdState> = { draft: "dr", needs_fix: "fix", verified: "ver", approved: "ok" };
const IC: Record<AdState, string> = { ok: "✓", ver: "✓", fix: "⚑", dr: "○" };
const PALETTE = [
  ["#EBDBC2", "#2E5B40"],
  ["#DEDFEC", "#262A33"],
  ["#cfe0bd", "#2f6b45"],
  ["#F2EADB", "#E8B58F"],
  ["#b9cfa0", "#c8641d"],
];
const TABS: Array<[Tab, string]> = [
  ["ads", "▣"],
  ["prods", "◧"],
  ["brands", "◈"],
];

const art = (bg: string, c: string) =>
  "data:image/svg+xml," +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" fill="${bg}"/><circle cx="60" cy="60" r="28" fill="${c}"/></svg>`,
  );
const artFor = (id: number) => {
  const p = PALETTE[Math.abs(id) % PALETTE.length];
  return art(p[0], p[1]);
};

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
    /* no storage: the choice lasts until the page closes */
  }
}

function apiBase(): string {
  const host = /^[\w.-]+$/.test(window.location.hostname) ? window.location.hostname : "localhost";
  const override = (window as unknown as { ADBANAO_API?: string }).ADBANAO_API;
  return (
    (override != null ? override : window.location.port === "5173" ? `http://${host}:8000` : "").replace(/\/$/, "") +
    "/api/v1"
  );
}

/** A list from the API; a person who is not signed in is sent to the sign-in page. */
async function getList<T>(path: string): Promise<T[]> {
  try {
    return await allPages((page) => request<Page<T>>("GET", page), path);
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) {
      go("/next/#signin");
      throw new Error("401");
    }
    throw e;
  }
}

// The lists seen last time, for the same person: coming back to the Dashboard shows them at once, then refreshes.
const seen: { uid: number | null; ads: Ad[] | null; prods: Product[] | null; brands: Brand[] | null } = {
  uid: null,
  ads: null,
  prods: null,
  brands: null,
};
const seenNow = () => {
  const uid = knownUser()?.id ?? null;
  return uid !== null && seen.uid === uid ? seen : null;
};

export function Dashboard() {
  const [lang, setLang] = useState<Lang>(store("adbanao-lang") === "bn" ? "bn" : "en");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [user, setUser] = useState<User | null>(() => knownUser());
  const [gateEmail, setGateEmail] = useState<string | null>(null); // set when the server wants the emailed code
  const [failed, setFailed] = useState(false);
  // The message at the bottom; it fades after 2.5 s but keeps its text, like the old page.
  const [toast, setToast] = useState<{ key: string; shown: boolean }>({ key: "", shown: false });
  const [tab, setTab] = useState<Tab>("ads");
  const [q, setQ] = useState("");
  const [ads, setAds] = useState<Ad[] | null>(() => seenNow()?.ads ?? null);
  const [adsErr, setAdsErr] = useState(false);
  const [prods, setProds] = useState<Product[] | null>(() => seenNow()?.prods ?? null);
  const [brands, setBrands] = useState<Brand[] | null>(() => seenNow()?.brands ?? null);
  const [errs, setErrs] = useState({ prods: false, brands: false });
  const [avatarStamp, setAvatarStamp] = useState<number | null>(() => (knownUser()?.has_avatar ? Date.now() : null));

  usePageChrome({ title: "Dashboard – AdBanao", css, fonts: FONTS });

  const t = (k: string, v?: Record<string, string>) => {
    let s = I18N[lang][k] || I18N.en[k] || k;
    if (v) for (const a of Object.keys(v)) s = s.split(`{${a}}`).join(v[a]);
    return s;
  };
  const nf = (n: number) => (lang === "bn" ? Number(n).toLocaleString("bn-BD") : Number(n).toLocaleString("en-US"));

  // the saved look, before the first paint
  useLayoutEffect(() => {
    setTheme((store("adbanao-theme") || store("theme")) === "dark" ? "dark" : "light");
  }, []);
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useLayoutEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const signout = () => {
    logout()
      .catch(() => {})
      .then(() => {
        go("/next/");
      });
  };

  useEffect(() => {
    // The lists are asked for at the same time as "who am I", not after it: one round trip less before the cards show.
    // If the person is not signed in they fail with 401 and the sign-in redirect below takes over.
    loadLists();
    requireUser("/next/#signin")
      .then((u) => {
        if (seen.uid !== u.id) Object.assign(seen, { uid: u.id, ads: null, prods: null, brands: null });
        setUser(u);
        if (u.needs_email_verification) setGateEmail(u.email);
        setAvatarStamp(u.has_avatar ? Date.now() : null);
        if (takeConfirmedNotice()) {
          setToast({ key: "emailOk", shown: true });
          setTimeout(() => setToast({ key: "emailOk", shown: false }), 2500);
        }
      })
      .catch((err: unknown) => {
        if ((err instanceof ApiError && err.status === 401) || isSuspended(err)) return; // on its way to sign-in
        setFailed(true);
      });
  }, []);

  function loadLists() {
    getList<AdRow>("/ads")
      .then((rows) => {
        const list = rows.map((a) => ({
          id: a.id,
          n: a.product_name,
          h: a.headline || "",
          s: STATUS[a.status] || "dr",
          v: a.updated_at,
          d: a.created_at,
        }));
        seen.ads = list;
        setAds(list);
        setAdsErr(false);
      })
      .catch((e: Error) => {
        if (e.message !== "401") {
          setAdsErr(true);
          setAds((cur) => cur || []);
        }
      });
    getList<Brand>("/brands")
      .then((b) => {
        seen.brands = b;
        setBrands(b);
        setErrs((x) => ({ ...x, brands: false }));
      })
      .catch((e: Error) => {
        if (e.message !== "401") {
          setErrs((x) => ({ ...x, brands: true }));
          setBrands((cur) => cur || []);
        }
      });
    getList<Product>("/products")
      .then((p) => {
        seen.prods = p;
        setProds(p);
        setErrs((x) => ({ ...x, prods: false }));
      })
      .catch((e: Error) => {
        if (e.message !== "401") {
          setErrs((x) => ({ ...x, prods: true }));
          setProds((cur) => cur || []);
        }
      });
  }

  const API = apiBase();
  const match = (s: string) => s.toLowerCase().includes(q.toLowerCase());
  const switchTab = (next: Tab) => {
    setTab(next);
    setQ("");
  };
  const open = (id: number) => {
    go("/next/create?ad=" + id);
  };

  const labels: HeaderLabels = {
    features: t("nav.features"),
    how: t("nav.how"),
    examples: t("nav.examples"),
    faq: t("nav.faq"),
    dash: t("dash"),
    create: t("menu.create"),
    profile: t("menu.profile"),
    admin: t("menu.admin"),
    out: t("menu.out"),
    langAria: t("aria.lang"),
    themeAria: t("aria.theme"),
    menuAria: t("aria.menu"),
  };
  const headerUser: HeaderUser | null = user
    ? {
        initial: (Array.from(user.display_name || user.email || "?")[0] || "?").toUpperCase(),
        name: user.display_name || user.email,
        email: user.email,
        isAdmin: user.role === "admin",
        avatarUrl: avatarStamp ? `${API}/users/me/avatar?t=${avatarStamp}` : null,
        accountLabel: t("aria.acct") + ": " + user.email,
        title: (user.display_name || "") + " (" + user.email + ")",
      }
    : null;

  const firstName = ((user && (user.display_name || user.email)) || "").trim().split(/\s+/)[0];
  const list = ads || [];
  const count = (f: (a: Ad) => boolean) => list.filter(f).length;
  const tile = (cls: string, icon: string, num: number, label: string) => (
    <div className={"stat " + cls}>
      <span className="ic" aria-hidden="true">
        {icon}
      </span>
      <b>{nf(num)}</b>
      <span>{label}</span>
    </div>
  );
  const loadingGrid = () => (
    <div className="grid sk-grid" role="status" aria-busy="true" aria-label={t("loading")}>
      {Array.from({ length: 6 }, (_, i) => (
        <div className="sk-card" key={i} />
      ))}
    </div>
  );

  const empty = (msg: string, link = false) => (
    <div className="empty">
      {msg}
      {link && (
        <>
          {" "}
          <a href="/next/create">{t("new")}</a>
        </>
      )}
    </div>
  );

  function grid() {
    if (tab === "ads") {
      if (adsErr) return empty(t("err"));
      if (ads === null) return loadingGrid();
      const shown = ads.filter((a) => match(a.n + " " + a.h));
      if (!shown.length) return ads.length ? empty(t("none")) : empty(t("noAds"), true);
      return <div className="grid">{shown.map(adCard)}</div>;
    }
    const rows = tab === "prods" ? prods : brands;
    if (errs[tab]) return empty(t("err"));
    if (rows === null) return loadingGrid();
    if (tab === "prods") {
      const names: Record<number, string> = {};
      (brands || []).forEach((b) => {
        names[b.id] = b.name;
      });
      const ps = (rows as Product[]).filter((p) => match(p.name + " " + (names[p.brand_id] || "")));
      if (!ps.length) return rows.length ? empty(t("none")) : empty(t("noProds"), true);
      return (
        <div className="grid">
          {ps.map((p) => {
            const price =
              p.price == null ? t("noprice") : (p.currency === "BDT" ? "৳" : p.currency + " ") + nf(Number(p.price));
            return (
              <div className="card" key={p.id} data-testid="product-card">
                <img className="th" alt="" src={artFor(p.id)} />
                <div className="ct">
                  <div>
                    <p className="nm" data-testid="card-name">
                      {p.name}
                    </p>
                    <span className="meta">{names[p.brand_id] || ""}</span>
                  </div>
                  <span className="meta">{price + (p.unit ? " · " + p.unit : "")}</span>
                </div>
              </div>
            );
          })}
        </div>
      );
    }
    const counts: Record<number, number> = {};
    (prods || []).forEach((p) => {
      counts[p.brand_id] = (counts[p.brand_id] || 0) + 1;
    });
    const bs = (rows as Brand[]).filter((b) => match(b.name));
    if (!bs.length) return rows.length ? empty(t("none")) : empty(t("noBrands"));
    return (
      <div className="grid">
        {bs.map((b) => {
          const sw = (b.primary_colors || []).concat(b.secondary_colors || []).slice(0, 6);
          return (
            <div className="card" key={b.id}>
              <div className="ct">
                <div>
                  <p className="nm">{b.name}</p>
                  <span className="meta">{t("prods.n", { n: nf(counts[b.id] || 0) })}</span>
                </div>
                {sw.length > 0 && (
                  <div className="swatches" aria-hidden="true">
                    {sw.map((c, i) => (
                      <i key={i} style={{ background: c }}></i>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  function adCard(a: Ad) {
    const when = a.d
      ? new Date(a.d).toLocaleDateString(lang === "bn" ? "bn-BD" : "en-GB", {
          day: "numeric",
          month: "short",
          year: "numeric",
        })
      : "";
    return (
      <div
        className="card click"
        data-testid="ad-card"
        key={a.id}
        tabIndex={0}
        role="link"
        onClick={() => open(a.id)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && e.target === e.currentTarget) open(a.id);
        }}
      >
        <img className="th" alt="" src={`${API}/ads/${a.id}/image?v=${encodeURIComponent(a.v)}`} />
        <div className="ct">
          <div>
            <p className="nm">{a.n}</p>
            <span className="meta">{a.h + (when ? " · " + when : "")}</span>
          </div>
          <div className="row2">
            <span className={"st " + a.s}>{IC[a.s] + " " + t("s." + a.s)}</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    // The old pages sat in a wrapper like this one, and the site's own styles (#root > div > header) reach in through it.
    <div style={{ display: "contents" }}>
      <AppHeader
        current="dashboard"
        user={headerUser}
        labels={labels}
        lang={{
          current: lang,
          onSwitch: () => {
            const next: Lang = lang === "en" ? "bn" : "en";
            remember("adbanao-lang", next);
            setLang(next);
          },
        }}
        themeMode={theme}
        placeholder="?"
        onSignOut={signout}
        onTheme={() => {
          const next = theme === "dark" ? "light" : "dark";
          setTheme(next);
          remember("adbanao-theme", next);
          remember("theme", next); // the profile and create pages read this older key
        }}
      />

      <main className="wrap db" id="db" data-testid="dashboard" aria-live="polite" hidden={!user && !failed}>
        {failed ? (
          <div className="empty">{t("err")}</div>
        ) : (
          <>
            <h1>{user ? t("hi", { name: firstName }) : t("hiPlain")}</h1>
            <p className="sub">{t("sub")}</p>
            <div className="stats">
              {tile("s-all", "▣", list.length, t("tab.ads"))}
              {tile(
                "s-ok",
                "✓",
                count((a) => a.s === "ok" || a.s === "ver"),
                t("s.ok"),
              )}
              {tile(
                "s-fix",
                "⚑",
                count((a) => a.s === "fix"),
                t("s.fix"),
              )}
              {tile(
                "s-dr",
                "○",
                count((a) => a.s === "dr"),
                t("s.dr"),
              )}
            </div>
            <div className="tabs" role="tablist">
              {TABS.map(([key, icon]) => (
                <button
                  className="tab"
                  role="tab"
                  data-testid={"tab-" + key}
                  key={key}
                  aria-selected={tab === key}
                  onClick={() => switchTab(key)}
                >
                  {icon + " " + t("tab." + key)}
                </button>
              ))}
            </div>
            <div className="bar">
              <label className="search">
                <span aria-hidden="true">⌕</span>
                <input
                  id="q"
                  type="search"
                  value={q}
                  placeholder={t("ph." + tab)}
                  aria-label={t("search")}
                  onChange={(e) => setQ(e.target.value)}
                />
              </label>
              <button className="btn" id="new" data-testid="new-ad" type="button" onClick={() => go("/next/create")}>
                {"＋ " + t("new")}
              </button>
            </div>
            <div id="g">{grid()}</div>
            <div className="foot">
              <span>{t(tab === "ads" ? "foot.ads" : "foot.live")}</span>
              <span>
                <a href="/next/privacy" target="_blank" rel="noopener">
                  {t("foot.privacy")}
                </a>
                {" · "}
                <a href="/next/terms" target="_blank" rel="noopener">
                  {t("foot.terms")}
                </a>
                {" · " + t("foot.limits")}
              </span>
            </div>
          </>
        )}
      </main>
      <div className={toast.shown ? "toast show" : "toast"} id="toast" data-testid="toast" role="status">
        {toast.key ? t(toast.key) : ""}
      </div>
      {gateEmail && <EmailGate email={gateEmail} onDone={() => location.reload()} onSignOut={signout} />}
    </div>
  );
}
