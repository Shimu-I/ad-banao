import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Trans, useTranslation } from "react-i18next";

import { deleteAccount, downloadBackup } from "@/features/profile";
import { errorSentence } from "@/shared/api/errorSentence";
import css from "./accountData.css?raw";

/**
 * The two warnings before an account is deleted. It lives in a React root of its own, on the page body, so nothing
 * the page does underneath (a refresh of the profile, a route change, a re-render) can take it away while the person
 * reads it. Only the close button, Escape, a press
 * outside the box or leaving the page close it.
 */
function DeleteAccountDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const [step, setStep] = useState<"warn" | "final">("warn");
  const [typed, setTyped] = useState("");
  const [password, setPassword] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  useEffect(() => {
    const style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", key);
    window.addEventListener("popstate", onClose);
    return () => {
      style.remove();
      document.removeEventListener("keydown", key);
      window.removeEventListener("popstate", onClose);
    };
  }, [onClose]);

  const download = async () => {
    setNote(t("account.export.busy"));
    setNote(await downloadBackup());
  };

  const remove = async () => {
    setBusy(true);
    setError("");
    try {
      await deleteAccount(password);
      window.location.replace("/next/");
    } catch (err) {
      const failed = t("account.delete.failed");
      setError(errorSentence(err, failed, failed));
      setBusy(false);
    }
  };

  return (
    <div className="confirm-back" role="presentation" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div
        className="confirm-box"
        role="dialog"
        aria-modal="true"
        aria-label={t("account.delete.go")}
        data-testid={step === "warn" ? "delete-warn" : "delete-final"}
      >
        <button type="button" className="confirm-x" aria-label={t("ui.close")} onClick={onClose}>
          ×
        </button>
        {step === "warn" ? (
          <>
            <h2>{t("account.delete.ask")}</h2>
            <p>{t("account.delete.what")}</p>
            <ul>
              <li>{t("account.delete.work")}</li>
              <li>{t("account.delete.profile")}</li>
            </ul>
            <p>
              <Trans i18nKey="account.delete.safest" components={{ b: <b /> }} />
            </p>
            {note && <p role="status">{note}</p>}
            <div className="confirm-actions">
              <button type="button" className="btn-line" onClick={download} data-testid="delete-backup">
                {t("account.delete.backup")}
              </button>
              <button
                type="button"
                className="btn pf-danger"
                data-testid="delete-continue"
                onClick={() => setStep("final")}
              >
                {t("account.delete.continue")}
              </button>
            </div>
          </>
        ) : (
          <>
            <h2>{t("account.delete.last")}</h2>
            <p className="confirm-warn" role="alert">
              {t("account.delete.warning")}
            </p>
            <label htmlFor="del-pw">{t("account.delete.password")}</label>
            <input
              id="del-pw"
              data-testid="delete-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <label htmlFor="del-word">
              <Trans i18nKey="account.delete.type" components={{ b: <b /> }} />
            </label>
            <input
              id="del-word"
              data-testid="delete-word"
              type="text"
              autoComplete="off"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
            />
            <label className="confirm-check">
              <input
                type="checkbox"
                data-testid="delete-sure"
                checked={sure}
                onChange={(e) => setSure(e.target.checked)}
              />
              <span>{t("account.delete.sure")}</span>
            </label>
            <p className="confirm-err" role="alert" data-testid="delete-error">
              {error}
            </p>
            <div className="confirm-actions">
              <button type="button" className="btn-line" onClick={() => setStep("warn")}>
                {t("account.delete.back")}
              </button>
              <button
                type="button"
                className="btn pf-danger"
                data-testid="delete-confirm"
                disabled={busy || !sure || password.length === 0 || typed.trim() !== "DELETE"}
                onClick={remove}
              >
                {t("account.delete.all")}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

/** Open the warning on the page body, in a root of its own. Only one can be open at a time. */
export function openDeleteDialog(): void {
  if (document.getElementById("delete-account-root")) return;
  const host = document.createElement("div");
  host.id = "delete-account-root";
  document.body.appendChild(host);
  const root = createRoot(host);
  const onClose = () => {
    root.unmount();
    host.remove();
  };
  root.render(<DeleteAccountDialog onClose={onClose} />);
}
