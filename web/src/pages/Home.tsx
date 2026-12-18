import { useEffect, useLayoutEffect, useReducer, useRef, useState, type CSSProperties } from "react";

import { flushSync } from "react-dom";

import { apiBase, logout, me, type User } from "@/lib/auth";
import "@/legacy/home.css";
import "@/legacy/compat.css";
import { AdArt, AdLeaves, type Art } from "./home/art";
import { AuthView, type AuthMode } from "./home/AuthView";
import { translate, type Lang } from "./home/copy";
import { EXAMPLES, fmt, parsePrice, removeWord, replaceWord, runChecks, type CheckItem, type Fix } from "./home/demo";
import { Features } from "./home/Features";
import { Showcase } from "./home/Showcase";
import { Sprite } from "./home/Sprite";
import { Steps } from "./home/Steps";

type AdKey = "name" | "feature" | "price";
const ACCOUNT: Record<Lang, Record<string, string>> = {
  en: { dash: "Dashboard", profile: "Profile", out: "Sign out", admin: "Admin", acct: "Account menu" },
  bn: { dash: "ড্যাশবোর্ড", profile: "প্রোফাইল", out: "সাইন আউট", admin: "অ্যাডমিন", acct: "অ্যাকাউন্ট মেনু" },
};

function stored(key: string): string | null {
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
const byId = (id: string) => document.getElementById(id);
const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const scrollToEl = (el: Element | null, block: ScrollLogicalPosition = "start") =>
  el?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block });
const isAuthHash = (h: string) => h === "#signin" || h === "#signup";

/** One line of the sample ad's checks, with its fix button when there is one. */
function CheckRow({ item, onFix }: { item: CheckItem; onFix: (f: Fix) => void }) {
  return (
    <li className="check" data-level={item.level}>
      <svg className="ck" aria-hidden="true">
        <use href={item.level === "ok" ? "#i-checkc" : "#i-flag"} />
      </svg>
      <span className="ck-msg">{item.msg}</span>
      {item.fix && (
        <button type="button" className="fix" onClick={() => onFix(item.fix!.do)}>
          {item.fix.label}
        </button>
      )}
    </li>
  );
}

/** Where the sample ad's price slider stands. */
function sliderFor(n: number) {
  const max = Math.max(1500, Math.ceil((n * 1.15) / 100) * 100);
  const value = Math.min(n, max);
  return { max, value, p: ((value / max) * 100).toFixed(1) + "%" };
}

/**
 * The home page at /next/: the sample ad maker (all in the browser), features, how it works, examples, questions,
 * and the sign-in and sign-up screen (#signin, #signup) shown under the nav bar.
 */
export function Home() {
  const [lang, setLang] = useState<Lang>(() => (stored("adbanao-lang") === "bn" ? "bn" : "en"));
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [user, setUser] = useState<User | null>(null);
  const [avatarStamp, setAvatarStamp] = useState<number | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [toast, setToast] = useState({ text: "", on: false });
  const [tourAt, setTourAt] = useState<number | null>(null);
  const [authMode, setAuthMode] = useState<AuthMode | null>(null);
  const [authSeq, setAuthSeq] = useState(0);
  const [assureReveal, setAssureReveal] = useState("");
  const [, paint] = useReducer((n: number) => n + 1, 0);
  const t = (k: string, v?: Record<string, string | number>) => translate(lang, k, v);

  // the sample ad: kept in a ref so a click handler always sees what was just typed
  const d = useRef({
    form: { name: "Classic Panjabi", price: "1299", feature: "Premium Cotton", adprice: "1299" },
    ad: { name: "Classic Panjabi", feature: "Premium Cotton", price: "৳1,299" } as Record<AdKey, string>,
    slider: sliderFor(1299),
    art: "panjabi" as Art,
    checked: false,
    approved: false,
    busy: false,
    checking: false,
  }).current;
  const adRefs = {
    name: useRef<HTMLSpanElement>(null),
    feature: useRef<HTMLParagraphElement>(null),
    price: useRef<HTMLDivElement>(null),
  };
  const nameIn = useRef<HTMLInputElement>(null);
  const priceIn = useRef<HTMLInputElement>(null);
  const checkRef = useRef<HTMLButtonElement>(null);
  const approveRef = useRef<HTMLButtonElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const winRef = useRef<HTMLDivElement>(null);
  const bandRef = useRef<HTMLElement>(null);
  const artRef = useRef<SVGSVGElement>(null);
  const headerRef = useRef<HTMLElement>(null);
  const avatarWrap = useRef<HTMLDivElement>(null);
  const toastTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const touring = useRef(false);
  const tRef = useRef(t);
  tRef.current = t;

  const say = (text: string) => {
    setToast({ text, on: true });
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast((x) => ({ ...x, on: false })), 3200);
  };

  /* ---------- the sample ad ---------- */
  // the editable words on the ad are written here, never by React, so typing in them keeps the cursor
  useLayoutEffect(() => {
    (Object.keys(adRefs) as AdKey[]).forEach((k) => {
      const el = adRefs[k].current;
      if (el && el.textContent !== d.ad[k]) el.textContent = d.ad[k];
    });
  });
  const valid = () => d.form.name.trim().length > 0 && parsePrice(d.form.price) > 0;
  const touch = () => {
    d.checked = false;
    d.approved = false;
    paint();
  };
  const setAdPrice = (n: number, from?: "field" | "badge" | "slider") => {
    if (from !== "field") d.form.adprice = String(n);
    if (from !== "badge") d.ad.price = "৳" + fmt(n);
    if (from !== "slider") d.slider = sliderFor(n);
    else d.slider = { ...d.slider, value: n, p: ((n / d.slider.max) * 100).toFixed(1) + "%" };
  };
  const syncAd = () => {
    d.ad.name = d.form.name.trim();
    d.ad.feature = d.form.feature.trim();
    const p = parsePrice(d.form.adprice);
    d.ad.price = p > 0 ? "৳" + fmt(p) : "৳—";
    if (p > 0) d.slider = sliderFor(p);
  };
  const typeForm = (k: "name" | "price" | "feature", v: string) => {
    d.form[k] = v;
    if (k !== "price") d.ad[k] = v;
    touch();
  };
  const typeAdPrice = (v: string) => {
    d.form.adprice = v;
    const p = parsePrice(v);
    if (p > 0) setAdPrice(p, "field");
    else d.ad.price = "৳—";
    touch();
  };
  const slide = (v: number) => {
    setAdPrice(v, "slider");
    touch();
  };
  const adEvents = (k: AdKey) => ({
    onInput: (e: { currentTarget: HTMLElement }) => {
      const text = e.currentTarget.textContent || "";
      d.ad[k] = text;
      if (k === "name") d.form.name = text;
      if (k === "feature") d.form.feature = text;
      if (k === "price") {
        const p = parsePrice(text);
        if (p > 0) setAdPrice(p, "badge");
      }
      touch();
    },
    onKeyDown: (e: { key: string; preventDefault: () => void; currentTarget: HTMLElement }) => {
      if (e.key === "Enter") {
        e.preventDefault();
        e.currentTarget.blur();
      }
    },
    onPaste: (e: { preventDefault: () => void; clipboardData: DataTransfer }) => {
      e.preventDefault();
      const text = (e.clipboardData.getData("text") || "").replace(/\s+/g, " ");
      document.execCommand("insertText", false, text);
    },
  });
  const setText = (k: "name" | "feature", v: string) => {
    d.ad[k] = v;
    d.form[k] = v;
  };
  const fix = (f: Fix) => {
    if (f.kind === "price") setAdPrice(f.to);
    else if (f.kind === "remove") setText(f.key, removeWord(d.ad[f.key], f.w));
    else setText(f.key, replaceWord(d.ad[f.key], f.w, f.s));
    touch();
  };
  async function checkAd() {
    if (d.busy) return;
    if (!valid()) {
      paint();
      (d.form.name.trim() ? priceIn : nameIn).current?.focus();
      return;
    }
    d.busy = true;
    d.checking = true;
    paint();
    await wait(reducedMotion() ? 0 : 600);
    d.checked = true;
    d.approved = false;
    d.busy = false;
    d.checking = false;
    paint();
  }
  const tryExample = (key: string) => {
    const ex = EXAMPLES[key];
    if (!ex) return;
    d.form = { name: ex.name, price: String(ex.price), feature: ex.feature, adprice: String(ex.price) };
    d.art = ex.art;
    d.checked = false;
    d.approved = false;
    syncAd();
    // the new words are on the page before it scrolls, so it lands where the old page did
    flushSync(() => {
      paint();
      void checkAd();
    });
    scrollToEl(stageRef.current);
  };
  async function copy() {
    const text = [d.ad.name.trim(), d.ad.feature.trim(), d.ad.price.trim()].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      say(t("copied"));
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;opacity:0;top:0;left:0";
      document.body.append(ta);
      ta.select();
      let ok = false;
      try {
        ok = document.execCommand("copy");
      } catch {
        ok = false;
      }
      ta.remove();
      say(ok ? t("copied") : t("copyFail"));
    }
  }

  const res = runChecks(d.form, d.ad, t);
  const issues = res.issues;
  const view = {
    items: res.items,
    level: d.approved ? "ok" : issues.some((i) => i.level === "err") ? "err" : issues.length ? "warn" : "ok",
    msg: d.approved
      ? t("st.approved")
      : issues.length
        ? issues.length === 1
          ? t("st.issue1")
          : t("st.issueN", { n: issues.length })
        : t("c.price.ok"),
    canApprove: d.checked && valid() && issues.length === 0,
    stage: !valid() ? 0 : !(d.checked && issues.length === 0) ? 2 : d.approved ? 4 : 3,
  };
  const demo = d;
  const setDemo = (f: (x: typeof d) => Partial<typeof d>) => {
    if (approveRef.current?.disabled) return;
    Object.assign(d, f(d));
    paint();
  };
  const form = d.form,
    slider = d.slider,
    art = d.art,
    busy = d.busy,
    checking = d.checking;

  /* ---------- buttons around the sample ---------- */
  const trySample = () => {
    me()
      .then(() => {
        location.href = "/next/create";
      })
      .catch(() => {
        location.hash = "#signin";
      });
  };
  async function tour() {
    if (touring.current) return;
    touring.current = true;
    scrollToEl(byId("how"), "center");
    await wait(reducedMotion() ? 100 : 500);
    for (let i = 0; i < 4; i++) {
      setTourAt(i);
      await wait(850);
      setTourAt(null);
    }
    touring.current = false;
  }
  const pickStep = (n: number) => {
    scrollToEl(stageRef.current);
    setTimeout(
      () => {
        const el =
          n === 1 ? nameIn.current : n === 2 ? adRefs.name.current : n === 3 ? checkRef.current : approveRef.current;
        el?.focus({ preventScroll: true });
      },
      reducedMotion() ? 0 : 450,
    );
  };

  /* ---------- the closing band ---------- */
  const fine = () => !reducedMotion() && matchMedia("(hover: hover) and (pointer: fine)").matches;
  const parallax = (e: { clientX: number; clientY: number; currentTarget: HTMLElement }) => {
    if (!fine()) return;
    const band = e.currentTarget,
      r = band.getBoundingClientRect();
    band.style.setProperty("--px", (((e.clientX - r.left) / r.width - 0.5) * 2).toFixed(3));
    band.style.setProperty("--py", (((e.clientY - r.top) / r.height - 0.5) * 2).toFixed(3));
  };
  const unparallax = (e: { currentTarget: HTMLElement }) => {
    if (!fine()) return;
    e.currentTarget.style.setProperty("--px", "0");
    e.currentTarget.style.setProperty("--py", "0");
  };
  const redraw = () => {
    const a = artRef.current;
    if (reducedMotion() || !a) return;
    a.classList.remove("redraw");
    void a.getBoundingClientRect();
    a.classList.add("redraw");
  };
  useEffect(() => {
    const band = bandRef.current;
    if (!band || !("IntersectionObserver" in window) || reducedMotion()) return;
    setAssureReveal(" pre");
    const io = new IntersectionObserver(
      (es) => {
        if (es.some((e) => e.isIntersecting)) {
          setAssureReveal(" in");
          io.disconnect();
        }
      },
      { threshold: 0.25 },
    );
    io.observe(band);
    return () => io.disconnect();
  }, []);

  /* one horizontal 360° turn of the ad card on the first scroll */
  useEffect(() => {
    let flipped = false,
      io: IntersectionObserver | null = null;
    const evs = ["scroll", "wheel", "touchmove", "keydown"];
    const flip = () => {
      const win = winRef.current;
      if (flipped || !win) return;
      const r = win.getBoundingClientRect();
      if (r.bottom < 0 || r.top > innerHeight) return;
      flipped = true;
      evs.forEach((ev) => window.removeEventListener(ev, flip, true));
      io?.disconnect();
      if (reducedMotion()) return;
      const wide = matchMedia("(min-width: 960px)").matches;
      const y0 = wide ? -9 : 0;
      const tf = (y: number) => `perspective(1600px) rotateY(${y}deg)` + (wide ? " rotateX(3deg) rotateZ(1.2deg)" : "");
      win.animate([{ transform: tf(y0) }, { transform: tf(y0 + 360) }], { duration: 1400, easing: "ease-in-out" });
    };
    evs.forEach((ev) => window.addEventListener(ev, flip, { passive: true, capture: true }));
    if ("IntersectionObserver" in window && winRef.current) {
      let first = true;
      io = new IntersectionObserver(
        () => {
          if (first) {
            first = false;
            return;
          }
          flip();
        },
        { threshold: [0.2, 0.5, 0.8] },
      );
      io.observe(winRef.current);
    }
    const timer = setTimeout(flip, 500);
    return () => {
      clearTimeout(timer);
      io?.disconnect();
      evs.forEach((ev) => window.removeEventListener(ev, flip, true));
    };
  }, []);

  /* ---------- language, theme, header ---------- */
  useLayoutEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  useLayoutEffect(() => {
    setTheme(stored("adbanao-theme") === "dark" ? "dark" : "light");
  }, []);
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  const switchLang = () => {
    const next = lang === "en" ? "bn" : "en";
    setLang(next);
    remember("adbanao-lang", next);
  };
  const switchTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    remember("adbanao-theme", next);
  };
  useEffect(() => {
    // "Get Started" and "Sign in" buttons anywhere on the page (data-act) open the sign-up or sign-in screen
    const act = (e: MouseEvent) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>("[data-act]");
      if (b) {
        setMobileOpen(false);
        if (b.dataset.act === "start") location.hash = "#signup";
        else if (b.dataset.act === "signin") location.hash = "#signin";
      }
      if (!avatarWrap.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("click", act);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("click", act);
      document.removeEventListener("keydown", esc);
    };
  }, []);

  /* ---------- the sign-in screen (#signin, #signup) ---------- */
  const goHome = (then: "home" | "start") => {
    if (isAuthHash(location.hash)) location.hash = "#top";
    setAuthMode(null);
    if (then === "start") setTimeout(() => byId("trySample")?.click(), 60);
  };
  useEffect(() => {
    // a refresh starts at the top (the hero), not at an old #section
    try {
      history.scrollRestoration = "manual";
    } catch {
      /* old browsers */
    }
    if (location.hash && !isAuthHash(location.hash)) {
      try {
        history.replaceState(null, "", location.pathname + location.search);
      } catch {
        /* the address stays */
      }
    }
    if (!isAuthHash(location.hash)) window.scrollTo(0, 0);
    let open = false;
    const route = () => {
      const h = location.hash;
      if (isAuthHash(h)) {
        open = true;
        setAuthMode(h === "#signup" ? "up" : "in");
        setAuthSeq((n) => n + 1);
        window.scrollTo(0, 0);
      } else if (open) {
        open = false;
        setAuthMode(null);
        if (h.length > 1) {
          const el = byId(h.slice(1));
          if (el) setTimeout(() => el.scrollIntoView(), 0);
        }
      }
    };
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape" && open) goHome("home");
    };
    addEventListener("hashchange", route);
    addEventListener("keydown", esc);
    route();
    return () => {
      removeEventListener("hashchange", route);
      removeEventListener("keydown", esc);
    };
    // goHome only reads the address
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const authOpen = authMode !== null;

  /* ---------- signed in: the round account button ---------- */
  const refreshUser = () =>
    me().then(
      (u) => {
        setUser(u);
        setAvatarStamp(u.has_avatar ? Date.now() : null);
        // leave the sign-in screen and show the home page with the badge
        if (isAuthHash(location.hash)) location.hash = "#top";
      },
      () => setUser(null),
    );
  useEffect(() => {
    void refreshUser();
  }, []);
  const signOut = () =>
    logout()
      .catch(() => {})
      .then(() => {
        setUser(null);
        location.href = "/next/";
      });
  const A = ACCOUNT[lang];
  const initial = user ? (Array.from((user.display_name || user.email || "?").trim())[0] || "?").toUpperCase() : "?";
  const avatarUrl = user && avatarStamp ? `${apiBase()}/users/me/avatar?t=${avatarStamp}` : null;
  const signedIn = !!user;
  const onlySm = signedIn ? { hidden: true, style: { display: "none" } } : {};
  return (
    <div style={{ display: "contents" }}>
      <Sprite />
      <header ref={headerRef}>
        {" "}
        <div className="wrap">
          {" "}
          <div className="hdr">
            {" "}
            <a href="#top" className="brand-link" aria-label="AdBanao">
              <span className="logo" aria-hidden="true">
                {"a."}
              </span>
              <span className="wordmark">{"AdBanao"}</span>
            </a>{" "}
            <nav className="nav" aria-label="Main">
              {" "}
              <a href="#features">{t("nav.features")}</a> <a href="#how">{t("nav.how")}</a>{" "}
              <a href="#examples">{t("nav.examples")}</a> <a href="#faq">{t("nav.faq")}</a>{" "}
            </nav>{" "}
            <div className="hdr-right">
              {" "}
              <button
                type="button"
                id="langBtn"
                data-testid="lang-toggle"
                className="pill"
                aria-label={t("aria.lang")}
                onClick={switchLang}
              >
                {" "}
                <span data-l="en" className={lang === "en" ? "on" : undefined}>
                  {"EN"}
                </span>
                {" / "}
                <span data-l="bn" className={lang === "bn" ? "on" : undefined}>
                  {"বাংলা"}
                </span>{" "}
              </button>{" "}
              <button
                type="button"
                id="themeBtn"
                className="ic-btn theme-btn"
                aria-label={t("aria.theme")}
                data-mode={theme}
                onClick={switchTheme}
              >
                {" "}
                <svg className="sun" aria-hidden="true">
                  <use href="#i-sun" />
                </svg>
                <svg className="moon" aria-hidden="true">
                  <use href="#i-moon" />
                </svg>{" "}
              </button>{" "}
              <a
                href="/next/dashboard"
                id="dashBtn"
                data-testid="dashboard-link"
                className={"btn-line sm sans dash-btn" + (signedIn ? " on" : "")}
              >
                {t("dash")}
              </a>{" "}
              <div className={"avatar-wrap" + (signedIn ? " on" : "")} id="avatarWrap" ref={avatarWrap}>
                {" "}
                <button
                  type="button"
                  className={avatarUrl ? "avatar has-photo" : "avatar"}
                  id="avatarBtn"
                  data-testid="avatar"
                  aria-haspopup="true"
                  aria-expanded={menuOpen ? "true" : "false"}
                  aria-label={user ? `${A.acct}: ${user.email}` : "Account menu"}
                  title={user ? `${user.display_name} (${user.email})` : undefined}
                  style={avatarUrl ? { backgroundImage: `url("${avatarUrl}")` } : undefined}
                  onClick={(e) => {
                    e.stopPropagation();
                    setMenuOpen((o) => !o);
                  }}
                >
                  {user ? initial : " ? "}
                </button>{" "}
                <div className="avatar-menu" id="avatarMenu" hidden={!menuOpen} role="menu">
                  {" "}
                  <div className="who">
                    <b id="avName" data-testid="account-name">
                      {user?.display_name}
                    </b>
                    <span id="avEmail">{user?.email}</span>
                  </div>{" "}
                  <a href="/next/dashboard" id="avDash" data-testid="menu-dashboard" role="menuitem">
                    {user ? A.dash : "Dashboard"}
                  </a>{" "}
                  <a href="/next/create" id="avCreate" role="menuitem">
                    {"Create ad"}
                  </a>{" "}
                  <a href="/next/profile" id="avProfile" role="menuitem">
                    {user ? A.profile : "Profile"}
                  </a>{" "}
                  <a href="/next/admin" id="avAdmin" role="menuitem" hidden={user?.role !== "admin"}>
                    {user ? A.admin : "Admin"}
                  </a>{" "}
                  <button type="button" id="avOut" role="menuitem" onClick={() => void signOut()}>
                    {user ? A.out : "Sign out"}
                  </button>{" "}
                </div>{" "}
              </div>{" "}
              <button type="button" className="link-plain only-sm" data-act="signin" {...onlySm}>
                {t("signin")}
              </button>{" "}
              <button type="button" className="btn sm only-sm" data-act="start" {...onlySm}>
                {" "}
                <span>{t("getStarted")}</span>
                <svg className="i" aria-hidden="true">
                  <use href="#i-arrow" />
                </svg>{" "}
              </button>{" "}
              <button
                type="button"
                id="menuBtn"
                className="ic-btn menu-btn"
                aria-expanded={mobileOpen ? "true" : "false"}
                aria-controls="mobileNav"
                aria-label={t("aria.menu")}
                onClick={() => setMobileOpen((o) => !o)}
              >
                {" "}
                <svg aria-hidden="true">
                  <use href={mobileOpen ? "#i-close" : "#i-menu"} />
                </svg>{" "}
              </button>{" "}
            </div>{" "}
          </div>{" "}
          <div
            id="mobileNav"
            className="mobile-nav"
            hidden={!mobileOpen}
            onClick={(e) => {
              if ((e.target as HTMLElement).closest("a")) setMobileOpen(false);
            }}
          >
            {" "}
            <a href="#features">{t("nav.features")}</a> <a href="#how">{t("nav.how")}</a>{" "}
            <a href="#examples">{t("nav.examples")}</a> <a href="#faq">{t("nav.faq")}</a>{" "}
            <button type="button" className="no-sm" data-act="signin" hidden={signedIn}>
              {t("signin")}
            </button>{" "}
            <button type="button" className="no-sm" data-act="start" hidden={signedIn}>
              {t("getStarted")}
            </button>{" "}
            {user && (
              <div id="mobAcct" style={{ display: "contents" }}>
                <a href="/next/dashboard" className="no-sm">
                  {A.dash}
                </a>
                <a href="/next/profile">{`${A.profile} (${user.display_name})`}</a>
                <a href="/next/admin" hidden={user.role !== "admin"}>
                  {A.admin}
                </a>
                <button type="button" onClick={() => void signOut()}>
                  {A.out}
                </button>
              </div>
            )}
          </div>{" "}
        </div>{" "}
      </header>{" "}
      <AuthView
        mode={authMode}
        seq={authSeq}
        lang={lang}
        theme={theme}
        headerRef={headerRef}
        onHome={goHome}
        onAuthed={refreshUser}
      />
      <main id="top" style={authOpen ? { display: "none" } : undefined}>
        {" "}
        <section className="hero">
          {" "}
          <div className="wrap hero-grid">
            {" "}
            <div className="hero-copy">
              {" "}
              <div className="eyebrow upper">
                <span>{t("eyebrow.create")}</span>
              </div>{" "}
              <h1 className="display">{t("h1")}</h1> <p className="lede">{t("lede")}</p>{" "}
              <div className="hero-note">
                {" "}
                <svg aria-hidden="true">
                  <use href="#i-shield-fill" />
                </svg>
                <span>{t("note")}</span>{" "}
              </div>{" "}
              <div className="flex flex-wrap gap-3">
                {" "}
                <button type="button" id="trySample" className="btn" onClick={trySample}>
                  {" "}
                  <span>{t("trySample")}</span>
                  <svg className="i" aria-hidden="true">
                    <use href="#i-arrow" />
                  </svg>{" "}
                </button>{" "}
                <button type="button" id="seeHow" className="btn-line" onClick={() => void tour()}>
                  {" "}
                  <svg className="i" aria-hidden="true">
                    <use href="#i-play" />
                  </svg>
                  <span>{t("seeHow")}</span>{" "}
                </button>{" "}
              </div>{" "}
            </div>{" "}
            <div className="stage" id="stage" ref={stageRef}>
              {" "}
              <svg className="stage-ticks" viewBox="0 0 60 56" aria-hidden="true">
                {" "}
                <g fill="none" stroke="currentColor" strokeWidth="4.5" strokeLinecap="round">
                  {" "}
                  <path className="tk tk1" d="M8 30l-4-18" /> <path className="tk tk2" d="M24 20l10-14" />{" "}
                  <path className="tk tk3" d="M38 38l18-6" />{" "}
                </g>{" "}
              </svg>{" "}
              <div className="win" role="group" aria-label="Ad maker" ref={winRef}>
                {" "}
                <div className="win-top" aria-hidden="true">
                  {" "}
                  <span className="logo">{"a."}</span>
                  <span className="wm">{"AdBanao"}</span>{" "}
                  <span className="win-links">
                    <span>{t("nav.how")}</span>
                    <span>{t("nav.features")}</span>
                    <span>{t("nav.faq")}</span>
                  </span>{" "}
                  <button type="button" className="btn" tabIndex={-1} data-act="start">
                    {" "}
                    <span>{t("startFree")}</span>{" "}
                  </button>{" "}
                </div>{" "}
                <div className="win-body">
                  {" "}
                  <form
                    className="win-form"
                    id="adForm"
                    noValidate
                    onSubmit={(e) => {
                      e.preventDefault();
                      void checkAd();
                    }}
                  >
                    {" "}
                    <h2>{t("f.title")}</h2> <label htmlFor="fName">{t("f.name")}</label>{" "}
                    <input
                      id="fName"
                      className="field"
                      type="text"
                      ref={nameIn}
                      value={form.name}
                      onChange={(e) => typeForm("name", e.target.value)}
                      maxLength={40}
                      autoComplete="off"
                    />{" "}
                    <label htmlFor="fPrice">{t("f.price")}</label>{" "}
                    <input
                      id="fPrice"
                      className="field"
                      type="text"
                      inputMode="decimal"
                      ref={priceIn}
                      value={form.price}
                      onChange={(e) => typeForm("price", e.target.value)}
                      maxLength={9}
                      autoComplete="off"
                    />{" "}
                    <label htmlFor="fFeature">{t("f.feature")}</label>{" "}
                    <input
                      id="fFeature"
                      className="field"
                      type="text"
                      value={form.feature}
                      onChange={(e) => typeForm("feature", e.target.value)}
                      maxLength={36}
                      autoComplete="off"
                    />{" "}
                    <label htmlFor="fAdPrice">{t("f.adprice")}</label>{" "}
                    <input
                      id="fAdPrice"
                      className="field"
                      type="text"
                      inputMode="decimal"
                      value={form.adprice}
                      onChange={(e) => typeAdPrice(e.target.value)}
                      maxLength={9}
                      autoComplete="off"
                    />{" "}
                    <input
                      id="fSlider"
                      className="range"
                      type="range"
                      min="0"
                      max={String(slider.max)}
                      step="1"
                      value={String(slider.value)}
                      style={{ "--p": slider.p } as CSSProperties}
                      onChange={(e) => slide(Number(e.target.value))}
                      aria-label="Ad price slider"
                    />{" "}
                    <button
                      type="submit"
                      id="checkBtn"
                      className="btn sans"
                      ref={checkRef}
                      disabled={busy}
                      aria-busy={busy ? "true" : undefined}
                    >
                      {" "}
                      <span id="checkLabel">{t(busy ? "f.checking" : "f.check")}</span>{" "}
                    </button>{" "}
                  </form>{" "}
                  <div className="win-out">
                    {" "}
                    <div className="ad" id="ad" data-art={art}>
                      {" "}
                      <svg
                        className="ad-leaves"
                        id="adLeaves"
                        viewBox="0 0 300 312"
                        preserveAspectRatio="xMidYMid slice"
                        aria-hidden="true"
                      >
                        <AdLeaves art={art} />
                      </svg>{" "}
                      <div className="ad-art" id="adArt" aria-hidden="true">
                        <AdArt art={art} />
                      </div>{" "}
                      <div className="ad-copy">
                        {" "}
                        <h3 className="ad-name">
                          {" "}
                          <span
                            id="adName"
                            ref={adRefs.name}
                            contentEditable
                            suppressContentEditableWarning
                            role="textbox"
                            aria-label="Ad product name"
                            spellCheck={false}
                            {...adEvents("name")}
                          />{" "}
                        </h3>{" "}
                        <p
                          className="ad-feature"
                          id="adFeature"
                          ref={adRefs.feature}
                          contentEditable
                          suppressContentEditableWarning
                          role="textbox"
                          aria-label="Ad key feature"
                          spellCheck={false}
                          {...adEvents("feature")}
                        />{" "}
                      </div>{" "}
                      <div
                        className="ad-price"
                        id="adPrice"
                        ref={adRefs.price}
                        contentEditable
                        suppressContentEditableWarning
                        role="textbox"
                        aria-label="Ad price"
                        spellCheck={false}
                        {...adEvents("price")}
                      />{" "}
                    </div>{" "}
                    <div
                      className={checking ? "status is-checking" : "status"}
                      id="status"
                      data-level={view.level}
                      role="status"
                      aria-live="polite"
                    >
                      {" "}
                      <span className="si">
                        <svg aria-hidden="true">
                          <use id="statusIcon" href={view.level === "ok" ? "#i-check" : "#i-alert"} />
                        </svg>
                      </span>{" "}
                      <span id="statusMsg">{view.msg}</span>{" "}
                      <button
                        type="button"
                        className="link-btn"
                        id="detailsBtn"
                        aria-expanded="true"
                        aria-controls="checkList"
                        hidden
                      >
                        {t("details")}
                      </button>{" "}
                    </div>{" "}
                    <ul className="checks" id="checkList">
                      {view.items.map((it, i) => (
                        <CheckRow key={i} item={it} onFix={fix} />
                      ))}
                    </ul>{" "}
                    <p className="hint hint-top" id="approveHint" hidden={demo.checked || demo.approved}>
                      {t("needCheck")}
                    </p>{" "}
                    <div className="actions">
                      {" "}
                      <button
                        type="button"
                        className="btn sans"
                        id="approveBtn"
                        ref={approveRef}
                        aria-describedby="approveHint"
                        disabled={demo.approved || !view.canApprove}
                        data-done={demo.approved ? "1" : ""}
                        onClick={() => setDemo((d) => ({ ...d, approved: true }))}
                      >
                        {" "}
                        <svg className="i" aria-hidden="true">
                          <use href="#i-check" />
                        </svg>
                        <span id="approveLabel">{t(demo.approved ? "approvedBtn" : "approveBtn")}</span>{" "}
                      </button>{" "}
                      <button
                        type="button"
                        className="btn-line sans"
                        id="copyBtn"
                        hidden={!demo.approved}
                        onClick={() => void copy()}
                      >
                        {t("copy")}
                      </button>{" "}
                    </div>{" "}
                  </div>{" "}
                </div>{" "}
              </div>{" "}
            </div>{" "}
          </div>{" "}
        </section>{" "}
        <section id="features" className="sect" style={{ scrollMarginTop: "1rem" }} aria-labelledby="featTitle">
          {" "}
          <div className="wrap">
            {" "}
            <div className="sect-head">
              {" "}
              <div className="eyebrow center upper">
                <span>{t("feat.eyebrow")}</span>
              </div>{" "}
              <h2 className="h2" id="featTitle">
                {t("feat.title")}
              </h2>{" "}
              <p className="sub">{t("feat.sub")}</p>{" "}
            </div>{" "}
            <Features t={t} lang={lang} />{" "}
          </div>{" "}
        </section>{" "}
        <section id="how" className="sect" aria-labelledby="howTitle">
          {" "}
          <div className="wrap">
            {" "}
            <div className="sect-head">
              {" "}
              <div className="eyebrow center upper">
                <span>{t("how.eyebrow")}</span>
              </div>{" "}
              <h2 className="h2" id="howTitle">
                {t("how.title")}
              </h2>{" "}
              <p className="sub">{t("how.sub")}</p>{" "}
            </div>{" "}
            <Steps t={t} stage={view.stage} tourAt={tourAt} onPick={pickStep} />
          </div>{" "}
        </section>{" "}
        <section id="examples" className="sect showcase" aria-labelledby="exTitle">
          {" "}
          <div className="wrap">
            {" "}
            <div className="sh-head">
              {" "}
              <div className="eyebrow center upper">
                <span>{t("ex.eyebrow")}</span>
              </div>{" "}
              <h2 className="sh-h2" id="exTitle">
                {t("ex.title")}
              </h2>{" "}
            </div>{" "}
            <Showcase t={t} lang={lang} onTry={tryExample} />{" "}
          </div>{" "}
        </section>{" "}
        <section
          className={"assure" + assureReveal}
          aria-labelledby="asrTitle"
          ref={bandRef}
          onPointerMove={parallax}
          onPointerLeave={unparallax}
        >
          {" "}
          <div className="wrap assure-in">
            {" "}
            <div className="assure-copy">
              {" "}
              <span className="assure-rule" aria-hidden="true" style={{ "--i": "0" } as CSSProperties}></span>{" "}
              <h2 id="asrTitle" style={{ "--i": "1" } as CSSProperties}>
                {t("bn.t")}
              </h2>{" "}
              <p style={{ "--i": "2" } as CSSProperties}>{t("bn.d")}</p>{" "}
              <button
                type="button"
                className="assure-btn"
                id="learnBtn"
                style={{ "--i": "3" } as CSSProperties}
                onClick={() => scrollToEl(byId("faq"))}
                onPointerEnter={redraw}
                onFocus={redraw}
              >
                {" "}
                <span>{t("learn")}</span>
                <span className="ab-ic" aria-hidden="true">
                  <svg>
                    <use href="#i-arrow" />
                  </svg>
                </span>{" "}
              </button>{" "}
            </div>{" "}
            <svg className="assure-art" viewBox="-40 -28 320 336" aria-hidden="true" ref={artRef}>
              {" "}
              <g className="al a3">
                {" "}
                <path
                  d="M120 12L214 46V132C214 190 172 236 120 268C68 236 26 190 26 132V46Z"
                  transform="translate(120 140) scale(1.24) translate(-120 -140)"
                />{" "}
              </g>{" "}
              <g className="al a2">
                {" "}
                <path
                  d="M120 12L214 46V132C214 190 172 236 120 268C68 236 26 190 26 132V46Z"
                  transform="translate(120 140) scale(1.12) translate(-120 -140)"
                />{" "}
              </g>{" "}
              <g className="al a1">
                {" "}
                <path className="main" d="M120 12L214 46V132C214 190 172 236 120 268C68 236 26 190 26 132V46Z" />{" "}
                <path className="chk" pathLength="100" d="M78 138L108 168L166 104" />{" "}
              </g>{" "}
            </svg>{" "}
          </div>{" "}
        </section>{" "}
        <section id="faq" className="sect" aria-labelledby="faqTitle">
          {" "}
          <div className="wrap">
            {" "}
            <div className="sect-head">
              {" "}
              <div className="eyebrow center upper">
                <span>{t("faq.eyebrow")}</span>
              </div>{" "}
              <h2 className="h2" id="faqTitle">
                {t("faq.title")}
              </h2>{" "}
            </div>{" "}
            <div className="faq-list">
              {" "}
              <details className="faq">
                {" "}
                <summary>
                  {" "}
                  <span>{t("q1")}</span>
                  <svg aria-hidden="true">
                    <use href="#i-chev" />
                  </svg>{" "}
                </summary>{" "}
                <p>{t("a1")}</p>{" "}
              </details>{" "}
              <details className="faq">
                {" "}
                <summary>
                  {" "}
                  <span>{t("q2")}</span>
                  <svg aria-hidden="true">
                    <use href="#i-chev" />
                  </svg>{" "}
                </summary>{" "}
                <p>{t("a2")}</p>{" "}
              </details>{" "}
              <details className="faq">
                {" "}
                <summary>
                  {" "}
                  <span>{t("q3")}</span>
                  <svg aria-hidden="true">
                    <use href="#i-chev" />
                  </svg>{" "}
                </summary>{" "}
                <p>{t("a3")}</p>{" "}
              </details>{" "}
              <details className="faq">
                {" "}
                <summary>
                  {" "}
                  <span>{t("q4")}</span>
                  <svg aria-hidden="true">
                    <use href="#i-chev" />
                  </svg>{" "}
                </summary>{" "}
                <p>{t("a4")}</p>{" "}
              </details>{" "}
            </div>{" "}
          </div>{" "}
        </section>{" "}
        <section className="cta" aria-labelledby="ctaTitle">
          {" "}
          <svg className="wave" viewBox="0 0 1440 54" preserveAspectRatio="none" aria-hidden="true">
            {" "}
            <path
              d="M0 0H1440V20C1300 52 1180 6 1010 26C840 46 700 4 520 24C340 44 180 8 0 34Z"
              fill="currentColor"
            />{" "}
          </svg>{" "}
          <svg className="cta-sky" viewBox="0 0 520 300" aria-hidden="true">
            {" "}
            <g fill="none" stroke="var(--sky-line)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
              {" "}
              <path d="M20 252q19-34 38 0M58 252q19-34 38 0M96 252q19-34 38 0M134 252q19-34 38 0M172 252q19-34 38 0M210 252q19-34 38 0" />{" "}
              <path d="M77 252V190M191 252V190M77 190L20 252M77 190L134 252M191 190L134 252M191 190L248 252M77 190Q134 214 191 190" />{" "}
              <path d="M20 256V300M96 256V300M172 256V300M248 256V300" />{" "}
            </g>{" "}
            <rect x="0" y="250" width="256" height="6" rx="2" fill="var(--sky-line)" />{" "}
            <g fill="var(--sky-line)">
              {" "}
              <rect x="262" y="226" width="22" height="80" /> <rect x="288" y="204" width="20" height="100" />{" "}
              <rect x="312" y="238" width="24" height="68" /> <rect x="350" y="236" width="122" height="70" />{" "}
              <path d="M374 236a36 36 0 0 1 72 0z" /> <path d="M408 202l2-26 2 26z" />{" "}
              <circle cx="410" cy="172" r="3.5" /> <path d="M350 236a16 16 0 0 1 32 0z" />{" "}
              <path d="M440 236a16 16 0 0 1 32 0z" /> <rect x="334" y="176" width="8" height="130" />{" "}
              <path d="M332 176l6-24 6 24z" /> <rect x="331" y="192" width="14" height="4" />{" "}
              <rect x="478" y="176" width="8" height="130" /> <path d="M476 176l6-24 6 24z" />{" "}
              <rect x="475" y="192" width="14" height="4" /> <rect x="498" y="150" width="8" height="156" />{" "}
              <circle cx="502" cy="164" r="9" /> <path d="M500 150v-32h4v32z" />{" "}
              <rect x="490" y="218" width="24" height="88" />{" "}
            </g>{" "}
            <g fill="var(--sky-hill)" opacity=".9">
              {" "}
              <path d="M358 292v-18a8 8 0 0 1 16 0v18zM392 292v-24a9 9 0 0 1 18 0v24zM430 292v-18a8 8 0 0 1 16 0v18z" />{" "}
            </g>{" "}
            <path d="M-10 276C60 262 140 292 240 276S400 268 540 284V310H-10Z" fill="var(--sky-hill)" />{" "}
          </svg>{" "}
          <div className="cta-ground" aria-hidden="true">
            {" "}
            <svg className="wv wv1" viewBox="0 0 2880 90" preserveAspectRatio="none">
              {" "}
              <path d="M0 52Q240 18 480 52T960 52T1440 52T1920 52T2400 52T2880 52V90H0Z" fill="var(--sage-2)" />
            </svg>
            <svg className="wv wv2" viewBox="0 0 2880 90" preserveAspectRatio="none">
              {" "}
              <path
                d="M0 58Q180 28 360 58T720 58T1080 58T1440 58T1800 58T2160 58T2520 58T2880 58V90H0Z"
                fill="var(--sky-line)"
              />
            </svg>
            <svg className="wv wv3" viewBox="0 0 2880 90" preserveAspectRatio="none">
              {" "}
              <path
                d="M0 66Q144 42 288 66T576 66T864 66T1152 66T1440 66T1728 66T2016 66T2304 66T2592 66T2880 66V90H0Z"
                fill="var(--sky-hill)"
              />{" "}
            </svg>{" "}
          </div>{" "}
          <div className="wrap">
            {" "}
            <div className="cta-copy">
              {" "}
              <div className="eyebrow center upper">
                <span>{t("cta.eyebrow")}</span>
              </div>{" "}
              <h2 className="h2" id="ctaTitle">
                {t("cta.title")}
              </h2>{" "}
              <button type="button" className="btn" data-act="start">
                {" "}
                <span>{t("cta.btn")}</span>
                <svg className="i" aria-hidden="true">
                  <use href="#i-arrow" />
                </svg>{" "}
              </button>{" "}
            </div>{" "}
          </div>{" "}
        </section>{" "}
      </main>
      <footer className="foot" style={authOpen ? { display: "none" } : undefined}>
        <div className="wrap">{t("foot")}</div>
      </footer>
      <div className={toast.on ? "toast show" : "toast"} id="toast" role="status" aria-live="polite">
        {toast.text}
      </div>
    </div>
  );
}
