import { useLayoutEffect, useState } from "react";

import { SunMoon } from "@/components/SunMoon";

function storedTheme(): "light" | "dark" {
  try {
    return localStorage.getItem("adbanao-theme") === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

export interface SiteTopProps {
  /** the link back to the site, on the right */
  backLabel?: string;
  /** when given, a language switch (English and Bangla) is shown next to the theme button */
  lang?: "en" | "bn";
  onLang?: (lang: "en" | "bn") => void;
}

/**
 * The brand bar at the top of the small pages (Privacy, Terms, forgot and reset password): the logo, the light and
 * dark switch, an optional language switch, and a link back to the site. It needs legal.css, which draws it.
 */
export function SiteTop({ backLabel = "Back to AdBanao", lang, onLang }: SiteTopProps) {
  const [theme, setTheme] = useState<"light" | "dark">(storedTheme);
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
    <header className={lang && onLang ? "legal-top has-lang" : "legal-top"}>
      <a className="legal-brand" href="/next/" aria-label="AdBanao home">
        <span className="legal-logo" aria-hidden="true">
          a.
        </span>
        AdBanao
      </a>
      <div className="legal-actions">
        {lang && onLang && (
          <button
            type="button"
            className="legal-lang"
            data-testid="lang-switch"
            onClick={() => onLang(lang === "bn" ? "en" : "bn")}
            aria-label={lang === "bn" ? "Switch to English" : "বাংলায় দেখুন"}
          >
            {lang === "bn" ? "EN" : "বাংলা"}
          </button>
        )}
        <button type="button" className="legal-theme" onClick={flip} aria-label="Switch light or dark">
          <SunMoon />
        </button>
        <a href="/next/">{backLabel}</a>
      </div>
    </header>
  );
}
