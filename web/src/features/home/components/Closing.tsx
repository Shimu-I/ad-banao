import { ArrowRight } from "lucide-react";
import { useTranslation } from "react-i18next";

import { buttonStyles } from "@/shared/ui";

import styles from "./Closing.module.css";
import { SectionHead } from "./SectionHead";

/** Each wave is twice as wide as the page and repeats, so it can flow without an end. */
const WAVES = [
  "M0 52Q240 18 480 52T960 52T1440 52T1920 52T2400 52T2880 52V90H0Z",
  "M0 58Q180 28 360 58T720 58T1080 58T1440 58T1800 58T2160 58T2520 58T2880 58V90H0Z",
  "M0 66Q144 42 288 66T576 66T864 66T1152 66T1440 66T1728 66T2016 66T2304 66T2592 66T2880 66V90H0Z",
];

/** The end of the page: a last way in, on a band with waves. */
export function Closing() {
  const { t } = useTranslation();
  return (
    <section className={styles.band} aria-labelledby="closing-title">
      <svg className={styles.edge} viewBox="0 0 1440 54" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 0H1440V20C1300 52 1180 6 1010 26C840 46 700 4 520 24C340 44 180 8 0 34Z" fill="currentColor" />
      </svg>
      <SectionHead id="closing-title" eyebrow={t("cta.eyebrow")} title={t("cta.title")}>
        <a href="/next/signup" className={buttonStyles({ size: "lg" })}>
          {t("cta.btn")}
          <ArrowRight aria-hidden="true" className="size-5" />
        </a>
      </SectionHead>
      <div className={styles.waves} aria-hidden="true">
        {WAVES.map((path) => (
          <svg key={path} viewBox="0 0 2880 90" preserveAspectRatio="none">
            <path d={path} fill="currentColor" />
          </svg>
        ))}
      </div>
    </section>
  );
}

/** The foot of the home page. */
export function SiteFooter() {
  const { t } = useTranslation();
  return (
    <footer className={styles.footer}>
      <p>{t("foot")}</p>
      <nav aria-label={t("home.legal")}>
        <a href="/next/terms">{t("home.terms")}</a>
        <a href="/next/privacy">{t("home.privacy")}</a>
      </nav>
    </footer>
  );
}
