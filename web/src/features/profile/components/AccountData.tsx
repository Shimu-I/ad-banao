import { Package } from "lucide-react";
import { type ReactNode, useRef, useState } from "react";
import { Trans, useTranslation } from "react-i18next";

import { serverMessage } from "@/shared/api/apiError";
import { API_BASE, apiFetch } from "@/shared/api/client";
import { Button, Notice } from "@/shared/ui";

import { downloadBackup } from "../downloadBackup";
import { openDeleteDialog } from "./DeleteAccountDialog";
import { ProfileCard } from "./ProfileCard";

/** What a backup brought back. */
type Restored = Record<"brands" | "products" | "ads", number>;

function Tile({ text, children }: { text: string; children: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-4 rounded-control border border-line p-4">
      <p className="flex-1 text-caption text-fg-soft">
        <Trans i18nKey={text} components={{ b: <b className="mb-1 block text-body text-fg" /> }} />
      </p>
      {children}
    </div>
  );
}

/**
 * The part of the profile for a person's own data: download a backup (their brands, products, ads and pictures in one
 * ZIP), restore one, and delete the account. Deleting asks for the password and says plainly what goes.
 */
export function AccountData() {
  const { t } = useTranslation();
  const [note, setNote] = useState("");
  const [restoreNote, setRestoreNote] = useState("");
  const pick = useRef<HTMLInputElement>(null);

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
      const answer = await apiFetch(`${API_BASE}/users/me/import`, { method: "POST", body });
      if (answer.ok) {
        const { brands, products, ads } = (await answer.json()) as Restored;
        setRestoreNote(t("account.import.done", { brands, products, ads }));
      } else setRestoreNote(await serverMessage(answer, t("account.import.failed")));
    } catch {
      setRestoreNote(t("account.import.failed"));
    }
    if (pick.current) pick.current.value = ""; // choosing the same file again must count as a change
  };

  return (
    <ProfileCard
      icon={Package}
      title={t("account.title")}
      lede={t("account.lede")}
      className="lg:col-span-2"
      data-testid="account-data"
    >
      <div className="grid gap-4 md:grid-cols-3">
        <Tile text="account.export">
          <Button variant="secondary" data-testid="backup-download" onClick={() => void download()}>
            {t("account.export.go")}
          </Button>
        </Tile>
        <Tile text="account.import">
          <Button variant="secondary" data-testid="restore-open" onClick={() => pick.current?.click()}>
            {t("account.import.go")}
          </Button>
          <input
            ref={pick}
            type="file"
            accept=".zip,application/zip"
            hidden
            data-testid="restore-file"
            onChange={(event) => void restore(event.target.files?.[0])}
          />
        </Tile>
        <Tile text="account.delete">
          <Button variant="secondary" className="text-error-fg" data-testid="delete-open" onClick={openDeleteDialog}>
            {t("account.delete.go")}
          </Button>
        </Tile>
      </div>
      <Notice tone="info" data-testid="backup-note">
        {note}
      </Notice>
      <Notice tone="info" data-testid="restore-note">
        {restoreNote}
      </Notice>
    </ProfileCard>
  );
}
