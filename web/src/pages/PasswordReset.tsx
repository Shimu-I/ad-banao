import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, ApiError } from "@/api/client";

const MIN_PASSWORD = 8;

function Shell({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <main className="mx-auto max-w-md px-4 py-16">
      <a href="/next/" className="font-sans text-sm font-semibold text-gray-900 underline">
        AdBanao
      </a>
      <h1 className="mt-4 text-3xl font-semibold">{title}</h1>
      {children}
    </main>
  );
}

const input = "mt-1 w-full rounded-lg border border-gray-300 bg-white px-3 py-2 font-sans";
const button = "mt-6 w-full rounded-lg bg-gray-900 px-4 py-2 font-sans font-semibold text-white disabled:opacity-60";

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

  return (
    <Shell title={t("pw.forgot.title")}>
      <p className="mt-3 text-gray-600">{t("pw.forgot.lede")}</p>
      {sent ? (
        <p className="mt-6 rounded-lg bg-gray-100 p-4" role="status" data-testid="forgot-sent">
          {sent}
        </p>
      ) : (
        <form onSubmit={submit} noValidate className="mt-6">
          <label htmlFor="forgot-email" className="font-sans text-sm font-semibold">
            {t("pw.email")}
          </label>
          <input
            id="forgot-email"
            data-testid="forgot-email"
            type="email"
            autoComplete="email"
            required
            className={input}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <p className="mt-2 text-sm text-red-700" role="alert" data-testid="forgot-error">
            {error}
          </p>
          <button type="submit" className={button} disabled={busy || !email.includes("@")} data-testid="forgot-submit">
            {t("pw.forgot.send")}
          </button>
        </form>
      )}
    </Shell>
  );
}

/** Set a new password with the token from the emailed link (/next/reset?token=...). */
export function ResetPassword() {
  const { t } = useTranslation();
  const token = new URLSearchParams(window.location.search).get("token") ?? "";
  const [password, setPassword] = useState("");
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
      <Shell title={t("pw.reset.done")}>
        <p className="mt-3" role="status" data-testid="reset-done">
          {t("pw.reset.doneText")}
        </p>
        <a href="/next/#signin" className={`${button} inline-block text-center`} data-testid="reset-signin">
          {t("pw.reset.signin")}
        </a>
      </Shell>
    );
  }
  return (
    <Shell title={t("pw.reset.title")}>
      {!token && (
        <p className="mt-3 text-red-700" role="alert">
          {t("pw.reset.noToken")}
        </p>
      )}
      <form onSubmit={submit} noValidate className="mt-6">
        <label htmlFor="reset-password" className="font-sans text-sm font-semibold">
          {t("pw.new")}
        </label>
        <input
          id="reset-password"
          data-testid="reset-password"
          type="password"
          autoComplete="new-password"
          className={input}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <p className="mt-1 text-sm text-gray-600">{t("pw.short")}</p>
        <p className="mt-2 text-sm text-red-700" role="alert" data-testid="reset-error">
          {error}
        </p>
        <button type="submit" className={button} disabled={busy || !token} data-testid="reset-submit">
          {t("pw.reset.save")}
        </button>
      </form>
    </Shell>
  );
}
