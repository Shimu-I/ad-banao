import { useQuery } from "@tanstack/react-query";
import { Outlet, useLocation } from "@tanstack/react-router";
import { useLayoutEffect } from "react";
import { useTranslation } from "react-i18next";

import { AccountMenu, logout, meQuery } from "@/features/auth";
import { NotificationBell } from "@/features/profile";
import { readStoredLang, setLang } from "@/shared/i18n";
import { go } from "@/shared/lib/nav";
import { cn } from "@/shared/lib/utils";
import { LanguageSwitch, ThemeSwitch } from "@/shared/ui";

const LINKS = [
  { path: "/dashboard", label: "dash" },
  { path: "/brands", label: "brands.title" },
  { path: "/products", label: "products.title" },
  { path: "/create", label: "home.create" },
];

const signOut = async () => {
  await logout().catch(() => undefined); // offline: signed out on this device all the same
  go("/next/");
};

/** The top bar of the signed-in pages with the page under it. Pages ask for it with `framed` in their route. */
export function AppFrame() {
  const { t, i18n } = useTranslation();
  const { data: user, dataUpdatedAt } = useQuery(meQuery);
  const { pathname } = useLocation();
  // The old pages keep the language to themselves and only store it, so it is read again when a page opens.
  useLayoutEffect(() => {
    setLang(readStoredLang());
  }, []);

  return (
    <div className="min-h-[calc(100dvh/var(--z,1))] bg-canvas font-sans text-body text-fg">
      <header className="sticky top-0 z-40 border-b border-line bg-canvas" style={{ viewTransitionName: "app-header" }}>
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-2 px-4 py-1">
          <a href="/next/" className="flex min-h-touch items-center gap-2 text-lead font-semibold">
            <span
              aria-hidden="true"
              className="flex size-8 items-center justify-center rounded-control bg-brand text-on-brand"
            >
              a.
            </span>
            <span className="sr-only sm:not-sr-only">AdBanao</span>
          </a>
          <nav
            aria-label={t("app.nav")}
            className="order-last flex w-full overflow-x-auto [scrollbar-width:none] md:order-none md:ml-4 md:w-auto"
          >
            {LINKS.map(({ path, label }) => {
              const here = pathname.endsWith(path);
              return (
                <a
                  key={path}
                  href={`/next${path}`}
                  data-testid={`nav-${path.slice(1)}`}
                  aria-current={here ? "page" : undefined}
                  className={cn(
                    "flex min-h-touch shrink-0 items-center border-b-2 border-transparent px-2 font-medium sm:px-3 text-fg-soft",
                    "hover:text-fg focus-visible:outline-3 focus-visible:-outline-offset-3 focus-visible:outline-focus",
                    here && "border-outline text-outline",
                  )}
                >
                  {t(label)}
                </a>
              );
            })}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <LanguageSwitch />
            <ThemeSwitch />
            {user ? (
              <>
                <NotificationBell lang={i18n.language === "bn" ? "bn" : "en"} />
                <AccountMenu user={user} photoVersion={dataUpdatedAt} onSignOut={() => void signOut()} />
              </>
            ) : null}
          </div>
        </div>
      </header>
      <Outlet />
    </div>
  );
}
