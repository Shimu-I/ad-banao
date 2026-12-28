import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { usePageTitle } from "@/shared/lib/usePageTitle";
import { BrandLink, LanguageSwitch, ThemeSwitch } from "@/shared/ui";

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

  return (
    <div className="flex min-h-[calc(100dvh/var(--z,1))] flex-col bg-canvas font-sans text-body text-fg">
      <div>
        <header className="mx-auto flex w-full max-w-6xl items-center gap-2 px-4 py-1">
          <BrandLink className="mr-auto" />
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
          <img src="/img/a267e8ab76.webp" alt="" width={1608} height={978} className="h-auto w-full rounded-card" />
          <p className="text-center font-medium text-fg-soft">{t("auth.tag")}</p>
        </div>
      </div>
    </div>
  );
}
