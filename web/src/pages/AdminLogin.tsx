import { useLayoutEffect, useState, type FormEvent } from "react";

import { adminLogin, ApiError } from "@/lib/auth";
import { usePageChrome } from "@/lib/usePageChrome";
import css from "@/legacy/pages/admin-login.css?raw";

type Lang = "en" | "bn";

const T = {
  en: {
    badge: "Admin area",
    title: "Admin sign in",
    sub: "Restricted area. Enter your admin email, password and secret word.",
    email: "Admin email",
    pw: "Password",
    secret: "Secret word",
    hint: "The secret word is a second password that only admins have.",
    go: "Verify and sign in",
    wait: "Checking…",
    normal: "Not an admin? Sign in as a normal user",
    back: "Back to the website",
    note: "Lost your secret word? Ask the person who runs the server. It cannot be reset from this page.",
    tag: "Secure access for AdBanao admins",
    emailPh: "admin@example.com",
    pwPh: "Enter your password",
    secretPh: "Your secret word",
    eEmail: "Enter a valid email address.",
    ePw: "Enter your password.",
    eSecret: "Enter your secret word.",
    show: "Show",
    hide: "Hide",
    bad: "Incorrect email, password or secret word.",
    suspended: "This account has been suspended. Contact support.",
    net: "Cannot reach the server. Check your connection and try again.",
    fail: "Something went wrong. Try again.",
  },
  bn: {
    badge: "অ্যাডমিন এলাকা",
    title: "অ্যাডমিন সাইন-ইন",
    sub: "সীমিত এলাকা। আপনার অ্যাডমিন ইমেইল, পাসওয়ার্ড ও সিক্রেট ওয়ার্ড দিন।",
    email: "অ্যাডমিন ইমেইল",
    pw: "পাসওয়ার্ড",
    secret: "সিক্রেট ওয়ার্ড",
    hint: "সিক্রেট ওয়ার্ড হলো দ্বিতীয় পাসওয়ার্ড, যা শুধু অ্যাডমিনদের কাছে থাকে।",
    go: "যাচাই করে সাইন-ইন",
    wait: "যাচাই হচ্ছে…",
    normal: "অ্যাডমিন নন? সাধারণ ব্যবহারকারী হিসেবে সাইন-ইন করুন",
    back: "ওয়েবসাইটে ফিরুন",
    note: "সিক্রেট ওয়ার্ড হারিয়ে ফেলেছেন? যিনি সার্ভার চালান তাঁকে বলুন। এই পেজ থেকে রিসেট করা যায় না।",
    tag: "অ্যাডবানাও অ্যাডমিনদের জন্য নিরাপদ প্রবেশ",
    emailPh: "admin@example.com",
    pwPh: "আপনার পাসওয়ার্ড দিন",
    secretPh: "আপনার সিক্রেট ওয়ার্ড",
    eEmail: "সঠিক ইমেইল ঠিকানা দিন।",
    ePw: "পাসওয়ার্ড দিন।",
    eSecret: "সিক্রেট ওয়ার্ড দিন।",
    show: "দেখান",
    hide: "লুকান",
    bad: "ইমেইল, পাসওয়ার্ড বা সিক্রেট ওয়ার্ড ভুল।",
    suspended: "এই অ্যাকাউন্ট স্থগিত। সাপোর্টের সঙ্গে যোগাযোগ করুন।",
    net: "সার্ভারে পৌঁছানো যাচ্ছে না। সংযোগ দেখে আবার চেষ্টা করুন।",
    fail: "কিছু একটা ভুল হয়েছে। আবার চেষ্টা করুন।",
  },
} as const;

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600;700&family=Hind+Siliguri:wght@400;500;600&family=Noto+Serif+Bengali:wght@600;700&display=swap",
];

function remember(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* storage is not available (private window): the choice just lasts until the page closes */
  }
}

/** The look chosen before (or the computer's own), set on the page before it is painted. */
function startingLook(): Lang {
  let theme: string | null = null;
  let lang: string | null = null;
  try {
    theme = localStorage.getItem("adbanao-theme");
    lang = localStorage.getItem("adbanao-lang");
  } catch {
    /* no storage */
  }
  if (theme !== "light" && theme !== "dark")
    theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", theme);
  document.documentElement.setAttribute("lang", lang === "bn" ? "bn" : "en");
  return lang === "bn" ? "bn" : "en";
}

const EMAIL_OK = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function EyeIcon() {
  return (
    <svg viewBox="0 0 24 24">
      <g className="shown">
        <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
        <circle cx="12" cy="12" r="3" />
      </g>
      <g className="off">
        <path d="M3 3l18 18M10.6 5.2A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4M6.5 6.6A16 16 0 0 0 2 12s3.6 7 10 7a10 10 0 0 0 4.3-1" />
      </g>
    </svg>
  );
}

export function AdminLogin() {
  const [lang, setLang] = useState<Lang>("en");
  const [email, setEmail] = useState("");
  const [pw, setPw] = useState("");
  const [secret, setSecret] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [showSecret, setShowSecret] = useState(false);
  const [badEmail, setBadEmail] = useState(false);
  const [badPw, setBadPw] = useState(false);
  const [badSecret, setBadSecret] = useState(false);
  const [xEmail, setXEmail] = useState("");
  const [xPw, setXPw] = useState("");
  const [xForm, setXForm] = useState("");
  const [busy, setBusy] = useState(false);

  useLayoutEffect(() => {
    setLang(startingLook());
  }, []);
  useLayoutEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const t = T[lang];
  usePageChrome({
    title: lang === "bn" ? "অ্যাডবানাও – অ্যাডমিন সাইন-ইন" : "AdBanao – Admin sign in",
    css,
    fonts: FONTS,
  });

  const switchLang = () => {
    const next: Lang = lang === "bn" ? "en" : "bn";
    remember("adbanao-lang", next);
    setXEmail("");
    setXPw("");
    setXForm("");
    setLang(next);
  };
  const switchTheme = () => {
    const root = document.documentElement;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    remember("adbanao-theme", next);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const mail = email.trim();
    setXForm("");
    const a = EMAIL_OK.test(mail);
    const b = !!pw;
    const c = !!secret;
    setBadEmail(!a);
    setXEmail(a ? "" : t.eEmail);
    setBadPw(!b);
    setXPw(b ? "" : t.ePw);
    setBadSecret(!c);
    if (!c) setXForm(t.eSecret);
    if (!(a && b && c)) {
      document.getElementById(!a ? "email" : !b ? "pw" : "secret")?.focus();
      return;
    }
    setBusy(true);
    adminLogin(mail, pw, secret).then(
      () => {
        window.location.href = "/next/admin";
      },
      (err: unknown) => {
        const status = err instanceof ApiError ? err.status : -1;
        const text = err instanceof Error ? err.message : "";
        setBusy(false);
        setSecret("");
        setXForm(
          status === 401 ? t.bad : status === 403 ? t.suspended : status === 0 || /reach/i.test(text) ? t.net : t.fail,
        );
      },
    );
  };

  const eyeLabel = (shown: boolean, what: "pw" | "secret") => `${shown ? t.hide : t.show} ${t[what].toLowerCase()}`;

  return (
    <div className="page">
      <div className="shell">
        <header className="top">
          <a className="brand" href="/next/" aria-label="AdBanao home">
            <span className="logo" aria-hidden="true">
              a.
            </span>
            AdBanao
          </a>
          <span className="sp"></span>
          <button
            className="pill"
            id="langBtn"
            data-testid="lang-toggle"
            type="button"
            aria-label="Switch language"
            onClick={switchLang}
          >
            <span data-l="en">EN</span>
            <span data-l="bn">বাংলা</span>
          </button>
          <button
            className="ic"
            id="themeBtn"
            type="button"
            aria-label="Switch between light and dark"
            onClick={switchTheme}
          >
            <svg className="sun" viewBox="0 0 24 24">
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
            </svg>
            <svg className="moon" viewBox="0 0 24 24">
              <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
            </svg>
          </button>
        </header>
        <div className="body">
          <main className="left">
            <div className="fc">
              <span className="badge">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z" />
                  <path d="M9 12l2 2 4-4" />
                </svg>
                <span>{t.badge}</span>
              </span>
              <h1>{t.title}</h1>
              <p className="sub">{t.sub}</p>
              <form id="form" noValidate onSubmit={submit}>
                <label htmlFor="email">{t.email}</label>
                <input
                  className={badEmail ? "in bad" : "in"}
                  id="email"
                  data-testid="admin-email"
                  type="email"
                  autoComplete="username"
                  inputMode="email"
                  placeholder={t.emailPh}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
                <div className="err" id="xEmail">
                  {xEmail}
                </div>

                <label htmlFor="pw">{t.pw}</label>
                <div className="pw">
                  <input
                    className={badPw ? "in bad" : "in"}
                    id="pw"
                    data-testid="admin-password"
                    type={showPw ? "text" : "password"}
                    autoComplete="current-password"
                    placeholder={t.pwPh}
                    value={pw}
                    onChange={(e) => setPw(e.target.value)}
                  />
                  <button
                    className={showPw ? "eye on" : "eye"}
                    type="button"
                    aria-label={eyeLabel(showPw, "pw")}
                    onClick={() => setShowPw(!showPw)}
                  >
                    <EyeIcon />
                  </button>
                </div>
                <div className="err" id="xPw">
                  {xPw}
                </div>

                <label htmlFor="secret">{t.secret}</label>
                <div className="pw">
                  <input
                    className={badSecret ? "in bad" : "in"}
                    id="secret"
                    data-testid="admin-secret"
                    type={showSecret ? "text" : "password"}
                    autoComplete="off"
                    placeholder={t.secretPh}
                    value={secret}
                    onChange={(e) => setSecret(e.target.value)}
                  />
                  <button
                    className={showSecret ? "eye on" : "eye"}
                    type="button"
                    aria-label={eyeLabel(showSecret, "secret")}
                    onClick={() => setShowSecret(!showSecret)}
                  >
                    <EyeIcon />
                  </button>
                </div>
                <div className="hint">
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M12 11v5M12 8h.01" />
                  </svg>
                  <span>{t.hint}</span>
                </div>
                <div className="err" id="xForm" role="alert">
                  {xForm}
                </div>

                <button className="btn" type="submit" id="go" data-testid="admin-signin" disabled={busy}>
                  {busy ? t.wait : t.go}
                </button>
              </form>
              <p className="alt">
                <a href="/next/#signin">{t.normal}</a>
              </p>
              <p className="skip">
                <a href="/next/">{t.back}</a>
              </p>
              <p className="note">{t.note}</p>
            </div>
          </main>
          <aside className="right" aria-hidden="true">
            <img className="ill" src="/assets/img/a267e8ab76.webp" alt="" width={1608} height={978} />
            <p className="tag">{t.tag}</p>
          </aside>
        </div>
      </div>
    </div>
  );
}
