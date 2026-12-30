import { useTranslation } from "react-i18next";

import { usePageTitle } from "@/shared/lib/usePageTitle";
import { cn } from "@/shared/lib/utils";
import { BrandLink, buttonStyles, LanguageSwitch, ThemeSwitch } from "@/shared/ui";

/** One notice in one language. */
export interface LegalText {
  title: string;
  lead: string;
  /** The headings, each with its text. */
  items: [heading: string, text: string][];
  /** The label of the link to the other notice. */
  otherLabel: string;
}

/** Turns "heading, then its text" blocks separated by a blank line into the list the page shows. */
export const parseNotice = (raw: string): LegalText["items"] =>
  raw
    .trim()
    .split(/\n\s*\n/)
    .map((block) => {
      const [heading, ...rest] = block.trim().split("\n");
      return [heading, rest.join(" ")];
    });

/** Props of {@link LegalPage}. */
export interface LegalPageProps {
  text: Record<"en" | "bn", LegalText>;
  /** Where the link to the other notice goes. */
  otherHref: string;
}

/** The page around the Privacy and Terms notices: the top bar, the notice, and the way to the other one. */
export function LegalPage({ text, otherHref }: LegalPageProps) {
  const { t, i18n } = useTranslation();
  const { title, lead, items, otherLabel } = text[i18n.language === "bn" ? "bn" : "en"];
  usePageTitle(`AdBanao – ${title}`);

  return (
    <div className="min-h-[calc(100dvh/var(--z,1))] bg-canvas px-4 pb-10 font-sans text-body text-fg">
      <header className="mx-auto flex w-full max-w-3xl items-center gap-2 py-1">
        <BrandLink className="mr-auto" />
        <LanguageSwitch data-testid="lang-switch" />
        <ThemeSwitch />
        {/* On a phone there is no room; the logo leads to the same page. */}
        <a href="/" className={cn(buttonStyles({ variant: "secondary" }), "max-sm:hidden")}>
          {t("legal.back")}
        </a>
      </header>
      <main className="mx-auto mt-3 w-full max-w-3xl rounded-card border border-line bg-surface p-6 shadow-raised sm:p-10">
        <h1 className="text-title font-semibold sm:text-display">{title}</h1>
        <p className="mt-2 text-lead text-fg-soft">{lead}</p>
        {items.map(([heading, body]) => (
          <section key={heading} className="mt-7 border-t border-line pt-5">
            <h2 className="text-heading font-semibold">{heading}</h2>
            <p className="mt-2">{body}</p>
          </section>
        ))}
      </main>
      <nav
        aria-label={otherLabel}
        className="mx-auto mt-6 flex w-full max-w-3xl flex-wrap items-center gap-x-6 gap-y-2 text-caption text-fg-soft"
      >
        <a
          href={otherHref}
          className="flex min-h-touch items-center font-semibold text-outline underline underline-offset-4"
        >
          {otherLabel}
        </a>
        <span>{t("legal.footer")}</span>
      </nav>
    </div>
  );
}
