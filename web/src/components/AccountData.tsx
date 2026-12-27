import { useEffect, useRef, useState } from "react";

import { serverMessage } from "@/shared/api/apiError";
import { API_BASE } from "@/shared/api/client";
import { downloadBackup } from "@/features/profile";
import { openDeleteDialog } from "./DeleteAccountDialog";
import css from "./accountData.css?raw";

/**
 * The Profile card for a person's own data: download a backup (their brands, products, ads and pictures in one ZIP)
 * and delete the account. Deleting asks for the password and says plainly what goes.
 */
export function AccountData() {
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
    setNote(await downloadBackup());
  };

  const restore = async (file: File | undefined) => {
    if (!file) return;
    setRestoreNote("Restoring...");
    const body = new FormData();
    body.append("file", file);
    try {
      const res = await fetch(API_BASE + "/users/me/import", { method: "POST", credentials: "include", body });
      if (!res.ok) throw new Error(await serverMessage(res, "Could not restore that file."));
      const data = await res.json().catch(() => ({}));
      setRestoreNote(
        `Restored ${data.brands} brands, ${data.products} products and ${data.ads} ads. Restored ads are drafts: open them and check them again.`,
      );
    } catch (err) {
      setRestoreNote(err instanceof Error ? err.message : "Could not restore that file.");
    }
    if (pick.current) pick.current.value = "";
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
          <button type="button" className="btn-line pf-out" data-testid="delete-open" onClick={openDeleteDialog}>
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
    </section>
  );
}
