import { useLayoutEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { SunMoon } from "@/shared/ui/SunMoon";

function storedTheme(): "light" | "dark" {
  try {
    return localStorage.getItem("adbanao-theme") === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

export interface SiteTopProps {
  /** the link back to the site, on the right */
  backLabel: string;
  lang: "en" | "bn";
  onLang: (lang: "en" | "bn") => void;
}

/**
 * The brand bar at the top of the legal notices: the logo, the light and dark switch, the language switch, and a link back to the site. It needs legal.css, which draws it.
 */
export function SiteTop({ backLabel, lang, onLang }: SiteTopProps) {
  const { t } = useTranslation();
  const other = lang === "bn" ? "en" : "bn";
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
    <header className="legal-top has-lang">
      <a className="legal-brand" href="/next/" aria-label={t("auth.home")}>
        <span className="legal-logo" aria-hidden="true" />
        AdBanao
      </a>
      <div className="legal-actions">
        <button
          type="button"
          className="legal-lang"
          data-testid="lang-switch"
          lang={other}
          onClick={() => onLang(other)}
        >
          {other === "bn" ? "বাংলা" : "English"}
        </button>
        <button type="button" className="legal-theme" onClick={flip} aria-label={t("aria.theme")}>
          <SunMoon />
        </button>
        <a href="/next/">{backLabel}</a>
      </div>
    </header>
  );
}
