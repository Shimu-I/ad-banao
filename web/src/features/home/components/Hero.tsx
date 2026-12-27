import { ArrowRight, Play, ShieldCheck, Sparkles } from "lucide-react";
import type { Dispatch, RefObject } from "react";
import { Trans, useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";
import { Button, buttonStyles } from "@/shared/ui";

import type { AdDemo as AdDemoState, AdDemoAction } from "../adDemo";
import adReady from "../assets/ad-ready.webp";
import chart from "../assets/chart.webp";
import detailsChecked from "../assets/details-checked.webp";
import image from "../assets/image.webp";
import megaphone from "../assets/megaphone.webp";

import { AdDemo } from "./AdDemo";
import styles from "./Hero.module.css";
import page from "./page.module.css";

const CHIPS = [
  { name: "details", src: detailsChecked },
  { name: "ready", src: adReady },
  { name: "megaphone", src: megaphone },
  { name: "image", src: image },
  { name: "chart", src: chart },
];

/** Props of {@link Hero}. */
export interface HeroProps {
  demo: AdDemoState;
  dispatch: Dispatch<AdDemoAction>;
  /** "Generate Ad" was pressed and the details are complete. */
  onGenerate: () => void;
  /** "See how it works" was pressed. */
  onTour: () => void;
  /** The part with the sample ad, to scroll to. */
  stage: RefObject<HTMLDivElement | null>;
}

/** The top of the home page: what AdBanao does, the way in, and a sample ad to try at once. */
export function Hero({ demo, dispatch, onGenerate, onTour, stage }: HeroProps) {
  const { t } = useTranslation();
  return (
    <section className={styles.hero} aria-labelledby="hero-title">
      <div className={styles.grid}>
        <div className={styles.copy}>
          <p className={page.eyebrow}>{t("eyebrow.create")}</p>
          <h1 id="hero-title" className={styles.headline}>
            <Trans i18nKey="h1" components={{ em: <em /> }} />
          </h1>
          <p className={styles.lede}>{t("lede")}</p>
          <p className={styles.note}>
            <ShieldCheck aria-hidden="true" />
            {t("note")}
          </p>
          <div className={styles.actions}>
            <a href="/next/create" className={cn(buttonStyles({ size: "lg" }), styles.pill)}>
              <Sparkles aria-hidden="true" className="size-5 shrink-0" />
              {t("trySample")}
              <ArrowRight aria-hidden="true" className="size-5 shrink-0" />
            </a>
            <Button variant="secondary" size="lg" className={styles.pill} onClick={onTour}>
              <Play aria-hidden="true" className="size-4 shrink-0 fill-current" />
              {t("seeHow")}
            </Button>
          </div>
        </div>
        <div ref={stage} className={styles.stage}>
          <div className={styles.chips} aria-hidden="true">
            {CHIPS.map(({ name, src }) => (
              <img key={name} src={src} alt="" className={styles[name]} />
            ))}
          </div>
          <AdDemo demo={demo} dispatch={dispatch} onGenerate={onGenerate} />
        </div>
      </div>
    </section>
  );
}
