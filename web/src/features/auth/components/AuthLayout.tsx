import { useLayoutEffect, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { readStoredLang, setLang } from "@/shared/i18n";
import { usePageTitle } from "@/shared/lib/usePageTitle";
import { LanguageSwitch, ThemeSwitch } from "@/shared/ui";

/** Props of {@link AuthLayout}. */
export interface AuthLayoutProps {
  title: ReactNode;
  /** The name in the browser tab, after "AdBanao". */
  tabTitle: string;
  /** One sentence under the title. */
  lede?: ReactNode;
  /** A word above the title that says where the person is. */
  badge?: ReactNode;
  children: ReactNode;
}

/** The frame of every page around signing in: the top bar, the form, and a picture beside it on wide screens. */
export function AuthLayout({ title, tabTitle, lede, badge, children }: AuthLayoutProps) {
  const { t } = useTranslation();
  usePageTitle(`AdBanao – ${tabTitle}`);
  // The old pages keep the language to themselves and only store it, so it is read again when a page opens.
  useLayoutEffect(() => {
    setLang(readStoredLang());
  }, []);

  return (
    <div className="flex min-h-[calc(100dvh/var(--z,1))] flex-col bg-canvas font-sans text-body text-fg">
      <div>
        <header className="mx-auto flex w-full max-w-6xl items-center gap-2 px-4 py-1">
          <a
            href="/next/"
            aria-label={t("auth.home")}
            className="mr-auto flex min-h-touch items-center gap-2 text-lead font-semibold"
          >
            <span
              aria-hidden="true"
              className="flex size-8 items-center justify-center rounded-control bg-brand text-on-brand"
            >
              a.
            </span>
            AdBanao
          </a>
          <LanguageSwitch />
          <ThemeSwitch />
        </header>
      </div>
      <div className="mx-auto flex w-full max-w-6xl flex-1 items-center gap-12 px-4 py-2">
        <main className="mx-auto flex w-full max-w-md flex-col gap-4">
          <div className="flex flex-col gap-1">
            {badge ? <p className="text-caption font-semibold text-outline">{badge}</p> : null}
            <h1 className="text-title font-semibold">{title}</h1>
            {lede ? <p className="text-fg-soft">{lede}</p> : null}
          </div>
          {children}
        </main>
        <div className="hidden flex-1 flex-col gap-4 lg:flex">
          <img
            src="/next/img/a267e8ab76.webp"
            alt=""
            width={1608}
            height={978}
            className="h-auto w-full rounded-card"
          />
          <p className="text-center font-medium text-fg-soft">{t("auth.tag")}</p>
        </div>
      </div>
    </div>
  );
}
