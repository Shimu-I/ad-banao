import { useTranslation } from "react-i18next";

import css from "@/pages/legal.css?raw";
import { SiteTop } from "@/components/SiteTop";
import { setLang } from "@/i18n";
import { usePageChrome } from "@/lib/usePageChrome";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600;700&family=Hind+Siliguri:wght@400;500;600&family=Noto+Serif+Bengali:wght@600;700&display=swap",
];

export interface LegalText {
  title: string;
  lead: string;
  items: Array<[string, string]>;
  /** the other notice, linked at the bottom */
  other: { href: string; label: string };
  /** the line at the bottom and the "back" link */
  footer: string;
  back: string;
}

export interface LegalPageProps {
  text: Record<"en" | "bn", LegalText>;
}

/** The page shell for the Privacy and Terms notices: the site's brand bar, light and dark, and a readable card. */
export function LegalPage({ text }: LegalPageProps) {
  const { i18n } = useTranslation();
  const lang = i18n.language === "bn" ? "bn" : "en";
  const { title, lead, items, other, footer, back } = text[lang];
  usePageChrome({ title: `AdBanao – ${title}`, css, fonts: FONTS, bodyClass: "legal" });

  return (
    <>
      <SiteTop lang={lang} onLang={setLang} backLabel={back} />
      <main className="legal-card">
        <h1>{title}</h1>
        <p className="legal-lead">{lead}</p>
        {items.map(([heading, text]) => (
          <section key={heading}>
            <h2>{heading}</h2>
            <p>{text}</p>
          </section>
        ))}
      </main>
      <nav className="legal-more" aria-label={other.label}>
        <a href={other.href}>{other.label}</a>
        <span>{footer}</span>
      </nav>
    </>
  );
}
