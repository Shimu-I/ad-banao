import { useLocation } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { usePageTitle } from "@/shared/lib/usePageTitle";
import { cn } from "@/shared/lib/utils";

import { addressOf } from "../address";

/** The menu: the last part of each page's address and the key of its name. */
const PAGES = [
  ["", "admin.overview"],
  ["users", "admin.users"],
  ["activity", "admin.activity"],
  ["analytics", "admin.analytics"],
  ["notifications", "admin.messages"],
  ["reports", "admin.reports"],
] as const;

/** Props of {@link AdminPage}. */
export interface AdminPageProps {
  title: string;
  /** One sentence under the title. */
  lede?: ReactNode;
  /** The buttons beside the title. */
  actions?: ReactNode;
  children: ReactNode;
}

/** The frame of every admin page: the menu, the title and the content. */
export function AdminPage({ title, lede, actions, children }: AdminPageProps) {
  const { t } = useTranslation();
  const here = useLocation({ select: ({ pathname }) => pathname.split("/admin")[1]?.split("/")[1] ?? "" });
  usePageTitle(`AdBanao – ${title}`);
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-6" data-testid="admin-page">
      <nav aria-label={t("admin.nav")} className="flex flex-wrap gap-2">
        {PAGES.map(([page, label]) => (
          <a
            key={page}
            href={addressOf(page)}
            aria-current={page === here ? "page" : undefined}
            data-testid={`admin-nav-${page || "overview"}`}
            className={cn(
              "flex min-h-touch items-center rounded-control border border-control px-3 font-medium hover:bg-sunken",
              "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus",
              page === here && "border-transparent bg-brand text-on-brand hover:bg-brand-strong",
            )}
          >
            {t(label)}
          </a>
        ))}
      </nav>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-1">
          <h1 className="text-title font-semibold wrap-anywhere">{title}</h1>
          {lede ? <p className="text-fg-soft">{lede}</p> : null}
        </div>
        {actions}
      </div>
      {children}
    </main>
  );
}
