import { useEffect, useRef, useState } from "react";
import { Trans, useTranslation } from "react-i18next";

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
  const { t } = useTranslation();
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
    setNote(t("account.export.busy"));
    setNote(await downloadBackup());
  };

  const restore = async (file: File | undefined) => {
    if (!file) return;
    setRestoreNote(t("account.import.busy"));
    const body = new FormData();
    body.append("file", file);
    try {
      const res = await fetch(API_BASE + "/users/me/import", { method: "POST", credentials: "include", body });
      if (!res.ok) throw new Error(await serverMessage(res, t("account.import.failed")));
      const data = await res.json().catch(() => ({}));
      setRestoreNote(t("account.import.done", { brands: data.brands, products: data.products, ads: data.ads }));
    } catch (err) {
      setRestoreNote(err instanceof Error ? err.message : t("account.import.failed"));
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
          <h2>{t("account.title")}</h2>
          <p>{t("account.lede")}</p>
        </div>
      </div>
      <div className="pf-tiles">
        <div className="pf-tile">
          <p>
            <Trans i18nKey="account.export" components={{ b: <b /> }} />
          </p>
          <button type="button" className="btn-line" data-testid="backup-download" onClick={download}>
            {t("account.export.go")}
          </button>
        </div>
        <div className="pf-tile">
          <p>
            <Trans i18nKey="account.import" components={{ b: <b /> }} />
          </p>
          <button type="button" className="btn-line" data-testid="restore-open" onClick={() => pick.current?.click()}>
            {t("account.import.go")}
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
            <Trans i18nKey="account.delete" components={{ b: <b /> }} />
          </p>
          <button type="button" className="btn-line pf-out" data-testid="delete-open" onClick={openDeleteDialog}>
            {t("account.delete.go")}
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
