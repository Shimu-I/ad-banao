import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Trans, useTranslation } from "react-i18next";

import { errorSentence } from "@/shared/api/errorSentence";
import { Button, Checkbox, IconButton, Input, Notice, PasswordInput } from "@/shared/ui";

import { deleteAccount } from "../api";
import { downloadBackup } from "../downloadBackup";

/** What the person types to show that they mean it; the same in every language. */
const WORD = "DELETE";

/** The first warning: what goes, and the offer of a backup. */
function Warning({ onContinue }: { onContinue: () => void }) {
  const { t } = useTranslation();
  const [note, setNote] = useState("");
  const download = async () => {
    setNote(t("account.export.busy"));
    setNote(await downloadBackup());
  };
  return (
    <>
      <h2 className="pr-12 text-heading font-semibold">{t("account.delete.ask")}</h2>
      <p>{t("account.delete.what")}</p>
      <ul className="list-disc pl-5">
        <li>{t("account.delete.work")}</li>
        <li>{t("account.delete.profile")}</li>
      </ul>
      <p>
        <Trans i18nKey="account.delete.safest" components={{ b: <b /> }} />
      </p>
      <Notice tone="info">{note}</Notice>
      <div className="flex flex-wrap justify-end gap-3">
        <Button variant="secondary" data-testid="delete-backup" onClick={() => void download()}>
          {t("account.delete.backup")}
        </Button>
        <Button variant="danger" data-testid="delete-continue" onClick={onContinue}>
          {t("account.delete.continue")}
        </Button>
      </div>
    </>
  );
}

/** The last warning: it asks for the password, the word and a tick, and then deletes the account. */
function LastWarning({ onBack }: { onBack: () => void }) {
  const { t } = useTranslation();
  const [password, setPassword] = useState("");
  const [typed, setTyped] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const remove = async () => {
    setBusy(true);
    setError("");
    try {
      await deleteAccount(password);
      window.location.replace("/");
    } catch (reason) {
      const failed = t("account.delete.failed");
      setError(errorSentence(reason, failed, failed));
      setBusy(false);
    }
  };

  return (
    <>
      <h2 className="pr-12 text-heading font-semibold">{t("account.delete.last")}</h2>
      <Notice tone="error">{t("account.delete.warning")}</Notice>
      <PasswordInput
        label={t("account.delete.password")}
        autoComplete="current-password"
        value={password}
        data-testid="delete-password"
        onChange={(event) => {
          setPassword(event.target.value);
        }}
      />
      <Input
        label={<Trans i18nKey="account.delete.type" components={{ b: <b /> }} />}
        autoComplete="off"
        value={typed}
        data-testid="delete-word"
        onChange={(event) => {
          setTyped(event.target.value);
        }}
      />
      <Checkbox
        label={t("account.delete.sure")}
        checked={sure}
        data-testid="delete-sure"
        onChange={(event) => {
          setSure(event.target.checked);
        }}
      />
      <Notice tone="error" data-testid="delete-error">
        {error}
      </Notice>
      <div className="flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onBack}>
          {t("account.delete.back")}
        </Button>
        <Button
          variant="danger"
          data-testid="delete-confirm"
          disabled={busy || !sure || !password || typed.trim() !== WORD}
          onClick={() => void remove()}
        >
          {t("account.delete.all")}
        </Button>
      </div>
    </>
  );
}

/**
 * The two warnings before an account is deleted. They live in a React root of their own, on the page body, so nothing the
 * page does underneath (a refresh of the profile, a route change) can take them away while the person reads them. Only
 * the close button, Escape, a press outside the box or leaving the page close them.
 */
function DeleteAccountDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const [last, setLast] = useState(false);

  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", key);
    window.addEventListener("popstate", onClose);
    return () => {
      document.removeEventListener("keydown", key);
      window.removeEventListener("popstate", onClose);
    };
  }, [onClose]);

  return (
    <div
      role="presentation"
      className="confirm-back fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 font-sans text-body"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("account.delete.go")}
        data-testid={last ? "delete-final" : "delete-warn"}
        className="relative flex max-h-full w-full max-w-lg flex-col gap-4 overflow-y-auto rounded-card border border-line bg-surface p-5 text-fg shadow-raised"
      >
        {last ? (
          <LastWarning
            onBack={() => {
              setLast(false);
            }}
          />
        ) : (
          <Warning
            onContinue={() => {
              setLast(true);
            }}
          />
        )}
        <IconButton label={t("ui.close")} icon={X} className="absolute top-3 right-3" onClick={onClose} />
      </div>
    </div>
  );
}

/** Opens the warnings on the page body, in a root of their own. Only one can be open at a time. */
export function openDeleteDialog(): void {
  if (document.getElementById("delete-account-root")) return;
  const host = document.createElement("div");
  host.id = "delete-account-root";
  document.body.append(host);
  const root = createRoot(host);
  const onClose = () => {
    root.unmount();
    host.remove();
  };
  root.render(<DeleteAccountDialog onClose={onClose} />);
}
