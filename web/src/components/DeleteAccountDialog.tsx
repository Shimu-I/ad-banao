import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

import { ApiError, request } from "@/lib/auth";
import { downloadBackup } from "@/lib/backup";
import css from "./accountData.css?raw";

/**
 * The two warnings before an account is deleted. It lives in a React root of its own, on the page body, so nothing
 * the page does underneath (a refresh of the profile, a route change, a re-render) can take it away while the person
 * reads it. Only its own buttons, Escape or leaving the page close it.
 */
function DeleteAccountDialog({ onClose }: { onClose: () => void }) {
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
    setNote("Preparing your backup...");
    setNote(await downloadBackup());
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
    <div className="confirm-back" role="presentation">
      <div
        className="confirm-box"
        role="dialog"
        aria-modal="true"
        aria-label="Delete my account"
        data-testid={step === "warn" ? "delete-warn" : "delete-final"}
        onClick={(e) => e.stopPropagation()}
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
            <div className="confirm-actions" style={{ justifyContent: "flex-start", marginTop: 0 }}>
              <button type="button" className="btn-line" onClick={download} data-testid="delete-backup">
                Download my backup first
              </button>
            </div>
            {note && <p role="status">{note}</p>}
            <div className="confirm-actions">
              <button type="button" className="btn-line" onClick={onClose}>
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
            <p className="confirm-warn" role="alert">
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
            <label className="confirm-check">
              <input
                type="checkbox"
                data-testid="delete-sure"
                checked={sure}
                onChange={(e) => setSure(e.target.checked)}
              />
              <span>I understand my account and everything in it will be deleted.</span>
            </label>
            <p className="confirm-err" role="alert" data-testid="delete-error">
              {error}
            </p>
            <div className="confirm-actions">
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
