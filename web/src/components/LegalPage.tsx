import { useTranslation } from "react-i18next";

import css from "@/pages/legal.css?raw";
import { SiteTop } from "@/components/SiteTop";
import { setLang } from "@/shared/i18n";
import { usePageChrome } from "@/legacy/usePageChrome";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600;700&family=Hind+Siliguri:wght@400;500;600&family=Noto+Serif+Bengali:wght@600;700&display=swap",
];

export interface LegalText {
  title: string;
  lead: string;
  items: Array<[string, string]>;
  /** the label of the link to the other notice */
  otherLabel: string;
}

/** Turn "heading, then its text" blocks separated by a blank line into the list the page shows. */
export function parseNotice(raw: string): Array<[string, string]> {
  return raw
    .trim()
    .split(/\n\s*\n/)
    .map((block) => {
      const [heading, ...rest] = block.trim().split("\n");
      return [heading, rest.join(" ")];
    });
}

const COMMON = {
  en: { footer: "AdBanao is a student project at United International University.", back: "Back to AdBanao" },
  bn: { footer: "AdBanao ইউনাইটেড ইন্টারন্যাশনাল ইউনিভার্সিটির একটি শিক্ষার্থী প্রকল্প।", back: "AdBanao-তে ফিরুন" },
};

export interface LegalPageProps {
  text: Record<"en" | "bn", LegalText>;
  /** where the link to the other notice goes */
  otherHref: string;
}

/** The page shell for the Privacy and Terms notices: the site's brand bar, light and dark, and a readable card. */
export function LegalPage({ text, otherHref }: LegalPageProps) {
  const { i18n } = useTranslation();
  const lang = i18n.language === "bn" ? "bn" : "en";
  const { title, lead, items, otherLabel } = text[lang];
  const { footer, back } = COMMON[lang];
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
      <nav className="legal-more" aria-label={otherLabel}>
        <a href={otherHref}>{otherLabel}</a>
        <span>{footer}</span>
      </nav>
    </>
  );
}
