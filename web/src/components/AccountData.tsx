import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { apiBase, ApiError, request } from "@/lib/auth";
import css from "./accountData.css?raw";

/**
 * The Profile card for a person's own data: download a backup (their brands, products, ads and pictures in one ZIP)
 * and delete the account. Deleting asks for the password and says plainly what goes.
 */
export function AccountData() {
  // null: closed; "warn": what goes and a backup offer; "final": the last warning, with the password.
  const [step, setStep] = useState<null | "warn" | "final">(null);
  const [typed, setTyped] = useState("");
  const [password, setPassword] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [restoreNote, setRestoreNote] = useState("");
  const pick = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);
    return () => style.remove();
  }, []);

  const download = async () => {
    setNote("Preparing your backup...");
    try {
      const res = await fetch(apiBase() + "/users/me/export", { credentials: "include" });
      if (!res.ok) throw new Error(String(res.status));
      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `adbanao-backup-${new Date().toISOString().slice(0, 10)}.zip`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
      setNote("Your backup is downloaded. Keep the file somewhere safe.");
    } catch {
      setNote("Could not make the backup. Please try again.");
    }
  };

  const restore = async (file: File | undefined) => {
    if (!file) return;
    setRestoreNote("Restoring...");
    const body = new FormData();
    body.append("file", file);
    try {
      const res = await fetch(apiBase() + "/users/me/import", { method: "POST", credentials: "include", body });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not restore that file.");
      setRestoreNote(
        `Restored ${data.brands} brands, ${data.products} products and ${data.ads} ads. Restored ads are drafts: open them and check them again.`,
      );
    } catch (err) {
      setRestoreNote(err instanceof Error ? err.message : "Could not restore that file.");
    }
    if (pick.current) pick.current.value = "";
  };

  const close = () => {
    setStep(null);
    setTyped("");
    setPassword("");
    setSure(false);
    setError("");
  };

  const remove = async () => {
    setBusy(true);
    setError("");
    try {
      await request("POST", "/users/me/delete", { password });
      window.location.replace("/next/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete the account. Please try again.");
      setBusy(false);
    }
  };

  return (
    <section className="pf-card pf-data" data-testid="account-data">
      <div className="pf-head">
        <span className="pf-ic" aria-hidden="true">
          📦
        </span>
        <div>
          <h2>Your data and account</h2>
          <p>Keep a copy of your work, or remove your account.</p>
        </div>
      </div>
      <div className="pf-tiles">
        <div className="pf-tile">
          <p>
            <b>Export data</b>Download your brands, products and ads, with their pictures, as one file you can keep.
          </p>
          <button type="button" className="btn-line" data-testid="backup-download" onClick={download}>
            Export my data
          </button>
        </div>
        <div className="pf-tile">
          <p>
            <b>Import data</b>Bring in the work from a backup file. Nothing you have now is changed.
          </p>
          <button type="button" className="btn-line" data-testid="restore-open" onClick={() => pick.current?.click()}>
            Import data
          </button>
          <input
            ref={pick}
            type="file"
            accept=".zip,application/zip"
            hidden
            data-testid="restore-file"
            onChange={(e) => restore(e.target.files?.[0])}
          />
        </div>
        <div className="pf-tile">
          <p>
            <b>Delete my account</b>Removes your account and everything you made. This cannot be undone.
          </p>
          <button type="button" className="btn-line pf-out" data-testid="delete-open" onClick={() => setStep("warn")}>
            Delete my account
          </button>
        </div>
      </div>
      {note && (
        <p role="status" data-testid="backup-note" className="msg ok">
          {note}
        </p>
      )}
      {restoreNote && (
        <p role="status" data-testid="restore-note" className="msg ok">
          {restoreNote}
        </p>
      )}
      {step &&
        createPortal(
          <div className="ad-back" role="presentation" onClick={close}>
            <div
              className="ad-box"
              role="dialog"
              aria-modal="true"
              aria-label="Delete my account"
              data-testid={step === "warn" ? "delete-warn" : "delete-final"}
              onClick={(e) => e.stopPropagation()}
              onKeyDown={(e) => e.key === "Escape" && close()}
            >
              {step === "warn" ? (
                <>
                  <h2>Delete your account?</h2>
                  <p>This removes for good:</p>
                  <ul>
                    <li>your brands, products and ads, and their pictures</li>
                    <li>your profile and sign-in on every device</li>
                  </ul>
                  <p>
                    <b>Safest first:</b> download a backup. You can restore it later in a new account.
                  </p>
                  <div className="ad-actions" style={{ justifyContent: "flex-start", marginTop: 0 }}>
                    <button type="button" className="btn-line" onClick={download} data-testid="delete-backup">
                      Download my backup first
                    </button>
                  </div>
                  {note && <p role="status">{note}</p>}
                  <div className="ad-actions">
                    <button type="button" className="btn-line" onClick={close}>
                      Keep my account
                    </button>
                    <button
                      type="button"
                      className="btn pf-danger"
                      data-testid="delete-continue"
                      onClick={() => setStep("final")}
                    >
                      Continue
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <h2>Last warning</h2>
                  <p className="ad-warn" role="alert">
                    Deleting your account cannot be undone. Nobody, including us, can bring it back.
                  </p>
                  <label htmlFor="del-pw">Your password</label>
                  <input
                    id="del-pw"
                    data-testid="delete-password"
                    type="password"
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <label htmlFor="del-word">
                    Type <b>DELETE</b> to confirm
                  </label>
                  <input
                    id="del-word"
                    data-testid="delete-word"
                    type="text"
                    autoComplete="off"
                    value={typed}
                    onChange={(e) => setTyped(e.target.value)}
                  />
                  <label className="ad-check">
                    <input
                      type="checkbox"
                      data-testid="delete-sure"
                      checked={sure}
                      onChange={(e) => setSure(e.target.checked)}
                    />
                    <span>I understand my account and everything in it will be deleted.</span>
                  </label>
                  <p className="ad-err" role="alert" data-testid="delete-error">
                    {error}
                  </p>
                  <div className="ad-actions">
                    <button type="button" className="btn-line" onClick={() => setStep("warn")}>
                      Back
                    </button>
                    <button
                      type="button"
                      className="btn pf-danger"
                      data-testid="delete-confirm"
                      disabled={busy || !sure || password.length === 0 || typed.trim() !== "DELETE"}
                      onClick={remove}
                    >
                      Delete everything
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>,
          document.body,
        )}
    </section>
  );
}
