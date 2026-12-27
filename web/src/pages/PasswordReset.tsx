import { type FormEvent, type ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, ApiError } from "@/shared/api/client";
import { SiteTop } from "@/components/SiteTop";
import { setLang } from "@/shared/i18n";
import { usePageChrome } from "@/lib/usePageChrome";
import legalCss from "@/pages/legal.css?raw";
import css from "@/pages/passwordReset.css?raw";

const MIN_PASSWORD = 8;
const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600;700&family=Hind+Siliguri:wght@400;500;600&family=Noto+Serif+Bengali:wght@600;700&display=swap",
];

const ICONS = {
  mail: (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <rect x="3" y="5" width="18" height="14" rx="2.5" />
      <path d="m3.5 7 8.5 6 8.5-6" />
    </svg>
  ),
  lock: (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <rect x="5" y="11" width="14" height="9" rx="2.5" />
      <path d="M8 11V8a4 4 0 0 1 8 0v3" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="m5 12.5 4.5 4.5L19 7.5" />
    </svg>
  ),
};

function Shell({
  title,
  icon,
  lede,
  children,
}: {
  title: string;
  icon: keyof typeof ICONS;
  lede?: string;
  children: ReactNode;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language === "bn" ? "bn" : "en";
  usePageChrome({ title: `AdBanao – ${title}`, css: legalCss + css, fonts: FONTS, bodyClass: "legal" });
  return (
    <>
      <SiteTop lang={lang} onLang={setLang} backLabel={t("pw.home")} />
      <main className="pw-card">
        <div className="pw-badge">{ICONS[icon]}</div>
        <h1>{title}</h1>
        {lede && <p className="pw-lede">{lede}</p>}
        {children}
      </main>
    </>
  );
}

/** Ask for a reset link. The answer never says whether the address has an account. */
export function ForgotPassword() {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const body = await api<{ detail: string }>("/auth/password/forgot", {
        method: "POST",
        body: JSON.stringify({ email: email.trim() }),
      });
      setSent(body.detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("pw.network"));
    } finally {
      setBusy(false);
    }
  }

  if (sent) {
    return (
      <Shell title={t("pw.forgot.sentTitle")} icon="mail">
        <p className="pw-sent" role="status" data-testid="forgot-sent">
          {sent}
        </p>
        <p className="pw-tips">{t("pw.forgot.tips")}</p>
        <button type="button" className="pw-link" onClick={() => setSent(null)}>
          {t("pw.forgot.again")}
        </button>
        <br />
        <a className="pw-link" href="/next/#signin">
          {t("pw.back")}
        </a>
      </Shell>
    );
  }
  return (
    <Shell title={t("pw.forgot.title")} icon="lock" lede={t("pw.forgot.lede")}>
      <form onSubmit={submit} noValidate className="pw-form">
        <label htmlFor="forgot-email">{t("pw.email")}</label>
        <div className="pw-field">
          <input
            id="forgot-email"
            data-testid="forgot-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <p className="pw-error" role="alert" data-testid="forgot-error">
          {error}
        </p>
        <button type="submit" className="pw-btn" disabled={busy || !email.includes("@")} data-testid="forgot-submit">
          {t("pw.forgot.send")}
        </button>
      </form>
      <a className="pw-link" href="/next/#signin">
        {t("pw.back")}
      </a>
    </Shell>
  );
}

/** Set a new password with the token from the emailed link (/next/reset?token=...). */
export function ResetPassword() {
  const { t } = useTranslation();
  const token = new URLSearchParams(window.location.search).get("token") ?? "";
  const [password, setPassword] = useState("");
  const [shown, setShown] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (password.length < MIN_PASSWORD) {
      setError(t("pw.short"));
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api<void>("/auth/password/reset", {
        method: "POST",
        body: JSON.stringify({ token, new_password: password }),
      });
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("pw.network"));
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <Shell title={t("pw.reset.done")} icon="check">
        <p className="pw-lede" role="status" data-testid="reset-done">
          {t("pw.reset.doneText")}
        </p>
        <a href="/next/#signin" className="pw-btn" data-testid="reset-signin">
          {t("pw.reset.signin")}
        </a>
      </Shell>
    );
  }
  return (
    <Shell title={t("pw.reset.title")} icon="lock" lede={t("pw.reset.lede")}>
      {!token && (
        <p className="pw-error" role="alert">
          {t("pw.reset.noToken")}
        </p>
      )}
      <form onSubmit={submit} noValidate className="pw-form">
        <label htmlFor="reset-password">{t("pw.new")}</label>
        <div className="pw-field has-toggle">
          <input
            id="reset-password"
            data-testid="reset-password"
            type={shown ? "text" : "password"}
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <button type="button" className="pw-toggle" onClick={() => setShown(!shown)} aria-pressed={shown}>
            {shown ? t("pw.hide") : t("pw.show")}
          </button>
        </div>
        <p className="pw-hint">{t("pw.short")}</p>
        <p className="pw-error" role="alert" data-testid="reset-error">
          {error}
        </p>
        <button type="submit" className="pw-btn" disabled={busy || !token} data-testid="reset-submit">
          {t("pw.reset.save")}
        </button>
      </form>
    </Shell>
  );
}
