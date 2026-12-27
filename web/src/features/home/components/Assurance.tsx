import { ArrowRight } from "lucide-react";
import type { PointerEvent } from "react";
import { useTranslation } from "react-i18next";

import { prefersLessMotion, useReveal } from "../motion";

import styles from "./Assurance.module.css";

const SHIELD = "M120 12L214 46V132C214 190 172 236 120 268C68 236 26 190 26 132V46Z";

/** Where the pointer is over the band, from -1 to 1: the outlines of the shield move with it. */
function lean({ currentTarget: band, clientX, clientY, pointerType }: PointerEvent<HTMLElement>): void {
  if (pointerType !== "mouse" || prefersLessMotion()) return;
  const { left, top, width, height } = band.getBoundingClientRect();
  band.style.setProperty("--lean-x", String(((clientX - left) / width) * 2 - 1));
  band.style.setProperty("--lean-y", String(((clientY - top) / height) * 2 - 1));
}

/** The dark band: "Helpful checks. Honest results." */
export function Assurance() {
  const { t } = useTranslation();
  const band = useReveal<HTMLElement>(0.25);
  return (
    <section ref={band} className={styles.band} aria-labelledby="assurance-title" onPointerMove={lean}>
      <div className={styles.inner}>
        <div className={styles.copy}>
          <h2 id="assurance-title">{t("bn.t")}</h2>
          <p>{t("bn.d")}</p>
          <a href="#faq" className={styles.more}>
            {t("learn")}
            <ArrowRight aria-hidden="true" />
          </a>
        </div>
        <svg className={styles.shield} viewBox="-40 -28 320 336" aria-hidden="true">
          <path d={SHIELD} className={styles.outer} />
          <path d={SHIELD} className={styles.middle} />
          <path d={SHIELD} className={styles.inside} />
          <path d="M78 138L108 168L166 104" pathLength="100" className={styles.tick} />
        </svg>
      </div>
    </section>
  );
}
