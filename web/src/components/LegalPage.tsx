import { useLayoutEffect, useState } from "react";

import css from "@/pages/legal.css?raw";
import { SunMoon } from "@/components/SunMoon";
import { usePageChrome } from "@/lib/usePageChrome";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600;700&family=Hind+Siliguri:wght@400;500;600&family=Noto+Serif+Bengali:wght@600;700&display=swap",
];

export interface LegalPageProps {
  title: string;
  lead: string;
  items: Array<[string, string]>;
  /** the other notice, linked at the bottom */
  other: { href: string; label: string };
}

function storedTheme(): "light" | "dark" {
  try {
    return localStorage.getItem("adbanao-theme") === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

/** The page shell for the Privacy and Terms notices: the site's brand bar, light and dark, and a readable card. */
export function LegalPage({ title, lead, items, other }: LegalPageProps) {
  const [theme, setTheme] = useState<"light" | "dark">(storedTheme);
  usePageChrome({ title: `AdBanao – ${title}`, css, fonts: FONTS, bodyClass: "legal" });
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const flip = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    try {
      localStorage.setItem("adbanao-theme", next);
    } catch {
      /* the choice just is not remembered */
    }
  };

  return (
    <>
      <header className="legal-top">
        <a className="legal-brand" href="/next/" aria-label="AdBanao home">
          <span className="legal-logo" aria-hidden="true">
            a.
          </span>
          AdBanao
        </a>
        <div className="legal-actions">
          <button type="button" className="legal-theme" onClick={flip} aria-label="Switch light or dark">
            <SunMoon />
          </button>
          <a href="/next/">Back to AdBanao</a>
        </div>
      </header>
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
      <nav className="legal-more" aria-label="More notices">
        <a href={other.href}>{other.label}</a>
        <span>AdBanao is a student project at United International University.</span>
      </nav>
    </>
  );
}
