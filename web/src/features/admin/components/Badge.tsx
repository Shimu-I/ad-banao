import { Ban, CircleCheck } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

import type { UserRow } from "../api";

/** A word or two about a person or a thing. */
export function Badge({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-control bg-sunken px-2 py-0.5 text-caption font-medium whitespace-nowrap",
        className,
      )}
    >
      {children}
    </span>
  );
}

/** Whether an account can sign in, in words, colour and icon. */
export function AccountStatus({ active }: { active: boolean }) {
  const { t } = useTranslation();
  const Icon = active ? CircleCheck : Ban;
  return (
    <span data-testid="user-status" data-active={active}>
      <Badge className={active ? "bg-success-bg text-success-fg" : "bg-error-bg text-error-fg"}>
        <Icon aria-hidden="true" className="size-4" />
        {t(active ? "admin.status.active" : "admin.status.suspended")}
      </Badge>
    </span>
  );
}

/** What sets an account apart: an admin, a demo account. */
export function AccountBadges({ user }: { user: Pick<UserRow, "role" | "is_demo"> }) {
  const { t } = useTranslation();
  return (
    <>
      {user.role === "admin" ? <Badge className="text-outline">{t("admin.role.admin")}</Badge> : null}
      {user.is_demo ? <Badge>{t("admin.demo")}</Badge> : null}
    </>
  );
}
