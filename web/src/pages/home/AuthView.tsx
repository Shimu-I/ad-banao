import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
  type RefObject,
} from "react";
import { createPortal } from "react-dom";

import {
  ApiError,
  isPendingSignup,
  login,
  signup,
  signupResend,
  signupVerify,
  takeSuspendedNotice,
  type PendingSignup,
} from "@/lib/auth";
import homeHtml from "@/legacy/home.html?raw";
import { AUTH, type Lang } from "./copy";
import { SunMoon } from "@/components/SunMoon";

export type AuthMode = "in" | "up";
type Theme = "light" | "dark";

/** The sign-in card's styles: the old page's frame stylesheet, reused as it is (like home.css for the page). */
const css = homeHtml.slice(homeHtml.indexOf("<style>") + "<style>".length, homeHtml.indexOf("</style>"));

/**
 * The code step's two small buttons ("Send again", "Use a different email") are real buttons, so they get the look of
 * the links beside them on the form (.alt a): same font and colour, underlined, no box.
 */
const codeButtonsCss = `
.alt .lnk{background:none;border:0;padding:0;margin:0;font:inherit;color:var(--outline);text-decoration:underline;text-underline-offset:3px;cursor:pointer}
.alt .lnk:hover:not(:disabled){color:var(--fg)}
.alt .lnk:focus-visible{outline:2px solid var(--brand);outline-offset:3px;border-radius:3px}
.alt .lnk:disabled{color:var(--soft);text-decoration:none;cursor:default}
:root[data-theme=dark] .alt .lnk{color:var(--outline)}
`;

/** The frame starts as this empty page; React then renders the card into its body. */
const SKELETON = `<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>AdBanao – Sign in</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600;700&family=Hind+Siliguri:wght@400;500;600&family=Noto+Serif+Bengali:wght@600;700&display=swap" rel="stylesheet">
<style>${css}${codeButtonsCss}</style></head><body></body></html>`;

/** Server answers that mean the email address itself was refused, shown under the email field. */
const EMAIL_CODES = ["disposable_email", "undeliverable_domain", "special_use_domain", "email_typo"];
const mail = (v: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim());

const FRAME_STYLE: CSSProperties = {
  border: 0,
  width: "100%",
  height: "calc(100svh / var(--z, 1) - var(--hdrH, 70px))",
  minHeight: 520,
  display: "block",
  background: "var(--bg)",
};

type EmailError = { text: string } | { typo: string };

/** A password box with its show / hide button. */
function PasswordBox(p: {
  inputRef: RefObject<HTMLInputElement | null>;
  bad: boolean;
  id: string;
  testid: string;
  auto: string;
  placeholder: string;
  eyeLabel: (shown: boolean) => string;
  onInput?: () => void;
}) {
  const [shown, setShown] = useState(false);
  return (
    <div className="pw">
      <input
        ref={p.inputRef}
        className={p.bad ? "in bad" : "in"}
        id={p.id}
        data-testid={p.testid}
        type={shown ? "text" : "password"}
        autoComplete={p.auto}
        placeholder={p.placeholder}
        onInput={p.onInput}
      />
      <button
        className={shown ? "eye on" : "eye"}
        type="button"
        aria-label={p.eyeLabel(shown)}
        onClick={() => setShown(!shown)}
      >
        <svg viewBox="0 0 24 24">
          <g className="shown">
            <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
            <circle cx="12" cy="12" r="3" />
          </g>
          <g className="off">
            <path d="M3 3l18 18M10.6 6.1A9.6 9.6 0 0 1 12 6c6.4 0 10 6 10 6a17 17 0 0 1-3.2 3.9M6.6 7.6A16 16 0 0 0 2 12s3.6 7 10 7a9.6 9.6 0 0 0 4-.9" />
          </g>
        </svg>
      </button>
    </div>
  );
}

export interface AuthViewProps {
  /** Which form the address asks for (#signin, #signup); null keeps the screen closed. */
  mode: AuthMode | null;
  /** Goes up each time the address opens the screen, so the frame starts afresh. */
  seq: number;
  lang: Lang;
  theme: Theme;
  headerRef: RefObject<HTMLElement | null>;
  onHome: (then: "home" | "start") => void;
  onAuthed: () => void;
}

/**
 * The sign-in and sign-up screen, under the home nav bar. It lives in an iframe (#authFrame) so its own styles
 * stay apart from the home page; React renders the card straight into the frame's body. The frame keeps its own
 * language and theme switches, which start from the home page's each time it opens.
 */
export function AuthView({ mode, seq, lang, theme, headerRef, onHome, onAuthed }: AuthViewProps) {
  const open = mode !== null;
  const [started, setStarted] = useState(false);
  if (open && !started) setStarted(true);
  const [doc, setDoc] = useState<Document | null>(null);
  const [hdrH, setHdrH] = useState(70);

  const [L, setL] = useState<Lang>(lang);
  const [fTheme, setFTheme] = useState<Theme>(theme);
  const [fMode, setFMode] = useState<AuthMode>("in");
  const [done, setDone] = useState(false);
  const [menu, setMenu] = useState(false);
  const [bad, setBad] = useState({ e1: false, p1: false, e2: false, p2: false });
  const [x1, setX1] = useState("");
  const [y1, setY1] = useState("");
  const [x2, setX2] = useState<EmailError>({ text: "" });
  const [z2, setZ2] = useState("");
  const [y2Red, setY2Red] = useState(false);
  const [busy, setBusy] = useState<"in" | "up" | "code" | null>(null);
  // after "Create account" with email set up: the code step (no account exists until the right code is typed)
  const [pending, setPending] = useState<PendingSignup | null>(null);
  const [codeMsg, setCodeMsg] = useState<{ text: string; bad: boolean }>({ text: "", bad: false });
  const [wait, setWait] = useState(0);

  const e1 = useRef<HTMLInputElement>(null);
  const p1 = useRef<HTMLInputElement>(null);
  const e2 = useRef<HTMLInputElement>(null);
  const p2 = useRef<HTMLInputElement>(null);
  const t2 = useRef<HTMLInputElement>(null);
  const fup = useRef<HTMLFormElement>(null);
  const codeBox = useRef<HTMLInputElement>(null);
  const keepDomain = useRef(false);
  const onHomeRef = useRef(onHome);
  onHomeRef.current = onHome;
  const t = (k: string) => AUTH[L][k];

  // the frame sits under the nav bar and fills the rest of the window
  useLayoutEffect(() => {
    if (!open) return;
    const size = () => setHdrH(headerRef.current ? headerRef.current.offsetHeight : 70);
    size();
    addEventListener("resize", size);
    return () => removeEventListener("resize", size);
  }, [open, headerRef]);

  // each opening starts from the home page's language and theme, on the form the address names
  useEffect(() => {
    if (!mode || !doc) return;
    setFTheme(theme);
    setL(lang);
    setDone(false);
    setPending(null);
    setMenu(false);
    setFMode(mode);
    if (mode === "in" && takeSuspendedNotice()) setY1(AUTH[lang].esusp);
    const timer = setTimeout(() => (mode === "up" ? e2 : e1).current?.focus({ preventScroll: true }), 60);
    return () => clearTimeout(timer);
    // only a new opening resets the frame; language and theme changes are followed below
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [seq, doc]);
  useEffect(() => {
    if (!open || !doc) return;
    setFTheme(theme);
    setL(lang);
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [lang, theme]);

  // the "send again" button counts down the minute the server makes people wait
  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  // what the frame's own page shows: its language, theme and title
  useLayoutEffect(() => {
    if (!doc) return;
    doc.documentElement.lang = L;
    doc.documentElement.dataset.theme = fTheme;
    doc.title = t(fMode === "up" ? "ttl2" : "ttl");
    doc.body.style.fontFamily = L === "bn" ? "var(--san)" : "";
  });

  // links inside the frame: switch forms, or go back to the home page
  useEffect(() => {
    if (!doc) return;
    const click = (e: MouseEvent) => {
      const el = e.target as Element;
      if (!el.closest(".um")) setMenu(false);
      const a = el.closest("a[href]");
      if (!a) return;
      const h = a.getAttribute("href");
      if (h === "#signin" || h === "#signup") {
        e.preventDefault();
        const m = h === "#signup" ? "up" : "in";
        setDone(false);
        setPending(null);
        setMenu(false);
        setFMode(m);
        try {
          history.replaceState(null, "", h);
        } catch {
          /* the address stays */
        }
      } else if (h === "#home" || h === "#start") {
        e.preventDefault();
        onHomeRef.current(h === "#start" ? "start" : "home");
      } else if (h === "#") e.preventDefault();
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") onHomeRef.current("home");
    };
    doc.addEventListener("click", click);
    doc.addEventListener("keydown", key);
    return () => {
      doc.removeEventListener("click", click);
      doc.removeEventListener("keydown", key);
    };
  }, [doc]);

  const switchLang = () => {
    setL(L === "en" ? "bn" : "en");
    setX1("");
    setY1("");
    setX2({ text: "" });
    setZ2("");
  };

  async function send(form: "in" | "up", setErr: (s: string) => void, call: () => Promise<unknown>) {
    setErr("");
    setBusy(form);
    try {
      const answer = await call();
      if (isPendingSignup(answer)) {
        setPending(answer);
        setCodeMsg({ text: "", bad: false });
        setWait(answer.resend_after);
        setTimeout(() => codeBox.current?.focus({ preventScroll: true }), 60);
        return;
      }
      setDone(true);
      setMenu(false);
      onAuthed();
    } catch (err) {
      const e = err instanceof ApiError ? err : new ApiError("", 0);
      if (e.code && EMAIL_CODES.includes(e.code)) {
        setBad((b) => ({ ...b, e2: true }));
        if (e.code === "email_typo") {
          const d = (e.detail as { suggestion?: string } | null)?.suggestion || "";
          setX2({ typo: d });
        } else setX2({ text: t(e.code) });
        return;
      }
      setErr(e.status === 401 ? t("ecred") : e.status === 409 ? t("edup") : e.status ? e.message : t("enet"));
    } finally {
      setBusy(null);
    }
  }

  const sayCode = (text: string, bad = false) => setCodeMsg({ text, bad });
  const submitCode = async (ev: FormEvent) => {
    ev.preventDefault();
    if (!pending) return;
    const code = codeBox.current!.value.trim();
    if (!/^\d{6}$/.test(code)) return sayCode(t("cdbad"), true);
    setBusy("code");
    sayCode("");
    try {
      await signupVerify(pending.signup_token, code);
      setDone(true);
      setMenu(false);
      setPending(null);
      onAuthed();
    } catch (err) {
      const e = err instanceof ApiError ? err : new ApiError("", 0);
      if (e.status === 404) {
        // the attempt is gone (a day old): back to the form
        setPending(null);
        setZ2(e.message);
      } else sayCode(e.status ? e.message : t("enet"), true);
    } finally {
      setBusy(null);
    }
  };
  const resendCode = async () => {
    if (!pending || wait > 0) return;
    setBusy("code");
    try {
      await signupResend(pending.signup_token);
      sayCode(t("cdn"));
      setWait(pending.resend_after);
    } catch (err) {
      const e = err instanceof ApiError ? err : new ApiError("", 0);
      const retry = /(\d+) seconds/.exec(e.message);
      if (e.status === 429 && retry) setWait(Number(retry[1]));
      if (e.status === 404) {
        setPending(null);
        setZ2(e.message);
      } else sayCode(e.status ? e.message : t("enet"), true);
    } finally {
      setBusy(null);
    }
  };

  const submitIn = (ev: FormEvent) => {
    ev.preventDefault();
    const email = e1.current!.value;
    const pw = p1.current!.value;
    const a = mail(email);
    const b = !!pw;
    setBad((s) => ({ ...s, e1: !a, p1: !b }));
    setX1(a ? "" : t("eem"));
    setY1(b ? "" : t("epw"));
    if (a && b) void send("in", setY1, () => login(email, pw));
    else (a ? p1 : e1).current?.focus();
  };
  const submitUp = (ev: FormEvent) => {
    ev.preventDefault();
    const a = mail(e2.current!.value);
    setBad((s) => ({ ...s, e2: !a }));
    setX2({ text: a ? "" : t("eem") });
    const p = p2.current!.value.length >= 8;
    setBad((s) => ({ ...s, p2: !p }));
    setY2Red(!p);
    const c = t2.current!.checked;
    setZ2(c ? "" : t("etm"));
    if (a && p && c) {
      const em = e2.current!.value.trim();
      const pw = p2.current!.value;
      void send("up", setZ2, () => signup(em, pw, em.split("@")[0], null, keepDomain.current));
    }
  };
  const clearEmail = () => {
    setBad((s) => ({ ...s, e2: false }));
    setX2({ text: "" });
  };

  const emailError =
    "typo" in x2 ? (
      <>
        <span>{t("etypo").replace("{d}", x2.typo) + " "}</span>
        <button
          type="button"
          className="lnk"
          data-testid="signup-use-suggestion"
          onClick={() => {
            const el = e2.current!;
            el.value = el.value.trim().replace(/@.*$/, "@" + x2.typo);
            clearEmail();
          }}
        >
          {t("euse").replace("{d}", x2.typo)}
        </button>
        {" · "}
        <button
          type="button"
          className="lnk"
          data-testid="signup-keep-domain"
          onClick={() => {
            keepDomain.current = true;
            clearEmail();
            fup.current?.requestSubmit();
          }}
        >
          {t("ekeep")}
        </button>
      </>
    ) : (
      x2.text
    );
  const agree =
    L === "bn" ? (
      <>
        {"আমি "}
        <a href="/next/terms" target="_blank" rel="noopener">
          {"শর্তাবলি"}
        </a>
        {" ও "}
        <a href="/next/privacy" target="_blank" rel="noopener">
          {"গোপনীয়তা নীতিতে"}
        </a>
        {" সম্মত"}
      </>
    ) : (
      <>
        {"I agree to the "}
        <a href="/next/terms" target="_blank" rel="noopener">
          {"Terms"}
        </a>
        {" and "}
        <a href="/next/privacy" target="_blank" rel="noopener">
          {"Privacy notice"}
        </a>
      </>
    );
  const cls = (base: string, isBad: boolean) => (isBad ? base + " bad" : base);

  const card = (
    <>
      {" "}
      <div className="page">
        <div className="shell">
          {" "}
          <div className="top">
            {" "}
            <a className="brand" href="#home" aria-label="AdBanao home">
              <span className="logo" aria-hidden="true">
                {"a."}
              </span>
              {"AdBanao"}
            </a>{" "}
            <span className="sp"></span>{" "}
            <button
              className="pill"
              id="lang"
              data-testid="auth-lang-toggle"
              type="button"
              aria-label="Switch language"
              onClick={switchLang}
            >
              <span data-l="en" className={L === "en" ? "on" : undefined}>
                {"EN"}
              </span>
              {" / "}
              <span data-l="bn" className={L === "bn" ? "on" : undefined}>
                {"বাংলা"}
              </span>
            </button>{" "}
            <button
              className="ic"
              id="theme"
              type="button"
              aria-label="Switch between light and dark"
              onClick={() => setFTheme(fTheme === "dark" ? "light" : "dark")}
            >
              <SunMoon />
            </button>{" "}
            <div className="um">
              <button
                className="ubtn"
                id="ub"
                type="button"
                aria-haspopup="true"
                aria-expanded={menu ? "true" : "false"}
                aria-label="Account menu"
                onClick={(e) => {
                  e.stopPropagation();
                  setMenu(!menu);
                }}
              >
                <span className="av">
                  <svg viewBox="0 0 24 24">
                    <circle cx="12" cy="8" r="4.2" />
                    <path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7z" />
                  </svg>
                </span>
                <svg className="ico" viewBox="0 0 24 24">
                  <path d="M6 9l6 6 6-6" />
                </svg>
              </button>{" "}
              <div className="menu" id="um" hidden={!menu}>
                <a href="#signin">{t("si")}</a>
                <a href="#signup">{t("ca")}</a>
                <a href="#" className="mo" id="lang2" onClick={switchLang}>
                  {"EN / বাংলা"}
                </a>
              </div>
            </div>{" "}
          </div>{" "}
          <div className="body">
            {" "}
            <div className="left">
              {" "}
              <div className="fc">
                {" "}
                <form id="fin" noValidate hidden={fMode !== "in" || done} onSubmit={submitIn}>
                  {" "}
                  <h1>{t("wb")}</h1>
                  <p className="sub">{t("wbs")}</p> <label htmlFor="e1">{t("em")}</label>
                  <input
                    ref={e1}
                    className={cls("in", bad.e1)}
                    id="e1"
                    data-testid="signin-email"
                    type="email"
                    autoComplete="email"
                    placeholder={t("emp")}
                  />
                  <div className="err" id="x1">
                    {x1}
                  </div>{" "}
                  <label htmlFor="p1">{t("pw")}</label>
                  <PasswordBox
                    inputRef={p1}
                    bad={bad.p1}
                    id="p1"
                    testid="signin-password"
                    auto="current-password"
                    placeholder={t("pwp")}
                    eyeLabel={(on) => t(on ? "hide" : "show")}
                  />
                  <div className="err" id="y1" data-testid="signin-error">
                    {y1}
                  </div>{" "}
                  <div className="fgt">
                    <a href="/next/forgot" target="_top" data-testid="signin-forgot">
                      {t("fg")}
                    </a>
                  </div>{" "}
                  <button className="btn" type="submit" data-testid="signin-submit" disabled={busy === "in"}>
                    {t("si")}
                  </button>{" "}
                  <p className="alt">
                    <span>{t("nw")}</span> <a href="#signup">{t("ca")}</a>
                  </p>{" "}
                  <p className="skip">
                    <a href="#home">{t("skip")}</a>
                  </p>{" "}
                </form>{" "}
                <form id="fup" ref={fup} noValidate hidden={fMode !== "up" || done || !!pending} onSubmit={submitUp}>
                  {" "}
                  <h1>{t("cy")}</h1>
                  <p className="sub">{t("cys")}</p> <label htmlFor="e2">{t("em")}</label>
                  <input
                    ref={e2}
                    className={cls("in", bad.e2)}
                    id="e2"
                    data-testid="signup-email"
                    type="email"
                    autoComplete="email"
                    placeholder={t("emp")}
                    onInput={() => (keepDomain.current = false)}
                  />
                  <div className="err" id="x2" data-testid="signup-email-error" role="alert">
                    {emailError}
                  </div>{" "}
                  <label htmlFor="p2">{t("pw")}</label>
                  <PasswordBox
                    inputRef={p2}
                    bad={bad.p2}
                    id="p2"
                    testid="signup-password"
                    auto="new-password"
                    placeholder={t("cpp")}
                    eyeLabel={(on) => t(on ? "hide" : "show")}
                    onInput={() => {
                      if (p2.current!.value.length >= 8) {
                        setBad((s) => ({ ...s, p2: false }));
                        setY2Red(false);
                      }
                    }}
                  />{" "}
                  <div className="hint">
                    <svg className="ico" viewBox="0 0 24 24">
                      <circle cx="12" cy="12" r="9" />
                      <path d="M12 11v5M12 8h.01" />
                    </svg>
                    <span id="y2" style={y2Red ? { color: "var(--err)" } : undefined}>
                      {t("hint")}
                    </span>
                  </div>{" "}
                  <label className="agree">
                    <input type="checkbox" id="t2" data-testid="signup-terms" ref={t2} onChange={() => setZ2("")} />
                    <span>{agree}</span>
                  </label>
                  <div className="err" id="z2" style={{ margin: "-.7rem 0 .9rem" }}>
                    {z2}
                  </div>{" "}
                  <button className="btn" type="submit" data-testid="signup-submit" disabled={busy === "up"}>
                    {t("cacc")}
                  </button>{" "}
                  <p className="alt">
                    <span>{t("ah")}</span> <a href="#signin">{t("si")}</a>
                  </p>{" "}
                  <p className="skip">
                    <a href="#home">{t("skip")}</a>
                  </p>{" "}
                  <p className="note">{t("note")}</p>{" "}
                </form>{" "}
                <form id="fcode" noValidate hidden={!pending || done} onSubmit={(ev) => void submitCode(ev)}>
                  {" "}
                  <h1>{t("cdt")}</h1>
                  <p className="sub" data-testid="signup-code-intro">
                    {t("cds")
                      .replace("{e}", pending?.email ?? "")
                      .replace("{m}", String(pending?.code_minutes ?? 10))}
                  </p>{" "}
                  <label htmlFor="c2">{t("cdl")}</label>
                  <input
                    ref={codeBox}
                    className="in"
                    id="c2"
                    data-testid="signup-code"
                    inputMode="numeric"
                    maxLength={6}
                    autoComplete="one-time-code"
                    placeholder="000000"
                    style={{ letterSpacing: ".35em", textAlign: "center", fontSize: "1.4rem" }}
                    onInput={(ev) => {
                      ev.currentTarget.value = ev.currentTarget.value.replace(/\D/g, "").slice(0, 6);
                    }}
                  />
                  <div
                    className="err"
                    id="c2e"
                    data-testid="signup-code-error"
                    role="alert"
                    style={codeMsg.bad ? undefined : { color: "var(--mut, inherit)" }}
                  >
                    {codeMsg.text}
                  </div>{" "}
                  <button className="btn" type="submit" data-testid="signup-code-submit" disabled={busy === "code"}>
                    {t("cdb")}
                  </button>{" "}
                  <p className="alt">
                    <button
                      type="button"
                      className="lnk"
                      data-testid="signup-code-resend"
                      disabled={busy === "code" || wait > 0}
                      onClick={() => void resendCode()}
                    >
                      {wait > 0 ? t("cdw").replace("{s}", String(wait)) : t("cdr")}
                    </button>
                    {" · "}
                    <button
                      type="button"
                      className="lnk"
                      data-testid="signup-code-back"
                      onClick={() => {
                        setPending(null);
                        setTimeout(() => e2.current?.focus({ preventScroll: true }), 60);
                      }}
                    >
                      {t("cdback")}
                    </button>
                  </p>{" "}
                </form>{" "}
                <div className="done" id="done" data-testid="signup-done" hidden={!done}>
                  <div className="chk">
                    <svg viewBox="0 0 24 24">
                      <path d="M5 12.5l4.5 4.5L19 7.5" />
                    </svg>
                  </div>
                  <h1>{t("dn")}</h1>
                  <p className="sub">{t("dns")}</p>
                  <a className="btn" href="#start" data-testid="signup-go">
                    {t("go")}
                  </a>
                </div>{" "}
              </div>{" "}
            </div>{" "}
            <div className="right">
              {" "}
              <img className="ill" src="/assets/img/a267e8ab76.webp" alt="" width="1608" height="978" />{" "}
              <p className="tag">{t("tag")}</p>{" "}
            </div>{" "}
          </div>{" "}
        </div>
      </div>{" "}
    </>
  );

  return (
    <div
      id="authView"
      hidden={!open}
      role="region"
      aria-label="Sign in or create an account"
      style={{ background: "var(--bg)", ["--hdrH" as string]: hdrH + "px" }}
    >
      <iframe
        id="authFrame"
        title="Sign in or create an account"
        style={FRAME_STYLE}
        data-ready={started ? "1" : undefined}
        srcDoc={started ? SKELETON : undefined}
        onLoad={(e) => {
          const d = e.currentTarget.contentDocument;
          if (d && d.body) setDoc(d);
        }}
      />
      {doc && createPortal(card, doc.body)}
    </div>
  );
}
