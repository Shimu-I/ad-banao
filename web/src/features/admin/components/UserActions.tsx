import { Ban, CircleCheck, LogOut, Shield } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Dialog, Notice, Textarea, useToast } from "@/shared/ui";

import { type UserDetail, useSignOutUser, useUpdateUser } from "../api";

/** What an admin can do to an account; each is also the start of its locale keys. */
type Action = "suspend" | "reactivate" | "promote" | "demote" | "signOut";

const CHANGES = {
  suspend: { is_active: false },
  reactivate: { is_active: true },
  promote: { role: "admin" },
  demote: { role: "user" },
} as const;

const MAX_REASON = 300;

/** The buttons that change an account. Each asks first; the server has the last word on the last admin. */
export function UserActions({ user, self }: { user: UserDetail; self: boolean }) {
  const { t } = useTranslation();
  const [asked, setAsked] = useState<Action | null>(null);
  const ask = (action: Action) => () => {
    setAsked(action);
  };
  const StatusIcon = user.is_active ? Ban : CircleCheck;
  const status = user.is_active ? "suspend" : "reactivate";
  const role = user.role === "admin" ? "demote" : "promote";
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <Button
          variant={user.is_active ? "danger" : "primary"}
          disabled={self}
          onClick={ask(status)}
          data-testid={`user-${status}`}
        >
          <StatusIcon aria-hidden="true" className="size-5" />
          {t(`admin.${status}`)}
        </Button>
        <Button variant="secondary" disabled={self} onClick={ask(role)} data-testid={`user-${role}`}>
          <Shield aria-hidden="true" className="size-5" />
          {t(`admin.${role}`)}
        </Button>
        <Button variant="secondary" onClick={ask("signOut")} data-testid="user-sign-out">
          <LogOut aria-hidden="true" className="size-5" />
          {t("admin.signOut")}
        </Button>
      </div>
      {self ? <p className="text-fg-soft">{t("admin.user.self")}</p> : null}
      {asked ? (
        <Confirm
          action={asked}
          user={user}
          onClose={() => {
            setAsked(null);
          }}
        />
      ) : null}
    </div>
  );
}

function Confirm({ action, user, onClose }: { action: Action; user: UserDetail; onClose: () => void }) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const update = useUpdateUser(user.id);
  const signOut = useSignOutUser(user.id);
  const [reason, setReason] = useState("");
  const pending = update.isPending || signOut.isPending;

  const confirm = () => {
    const onSuccess = () => {
      onClose();
      toast(t(`admin.${action}.done`), "success");
    };
    if (action === "signOut") {
      signOut.mutate(undefined, { onSuccess });
      return;
    }
    const note = action === "suspend" ? reason.trim() : "";
    update.mutate({ ...CHANGES[action], ...(note ? { reason: note } : {}) }, { onSuccess });
  };

  return (
    <Dialog
      open
      onClose={onClose}
      holdsInput={action === "suspend"}
      title={t(`admin.${action}.title`)}
      description={t(`admin.${action}.text`, { n: user.display_name })}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t("ui.cancel")}
          </Button>
          <Button
            variant={action === "suspend" || action === "demote" ? "danger" : "primary"}
            loading={pending}
            onClick={confirm}
            data-testid="confirm-yes"
          >
            {t(`admin.${action}`)}
          </Button>
        </>
      }
    >
      {action === "suspend" ? (
        <Textarea
          label={t("admin.suspend.reason")}
          hint={t("admin.suspend.example")}
          maxLength={MAX_REASON}
          value={reason}
          data-testid="suspend-reason"
          onChange={(event) => {
            setReason(event.target.value);
          }}
        />
      ) : null}
      <Notice tone="error" data-testid="confirm-problem">
        {errorText(update.error ?? signOut.error)}
      </Notice>
    </Dialog>
  );
}
