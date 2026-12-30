import { ArrowRight, Box, Check, CircleCheck, SearchCheck, Sparkles } from "lucide-react";
import { Fragment, type RefObject } from "react";
import { useTranslation } from "react-i18next";

import page from "./page.module.css";
import { SectionHead } from "./SectionHead";
import styles from "./Workflow.module.css";

const ICONS = [Box, Sparkles, SearchCheck, CircleCheck];

/** Props of {@link Workflow}. */
export interface WorkflowProps {
  ref: RefObject<HTMLElement | null>;
  /** The step the sample ad has reached, counted from 0. */
  reached: number;
  /** Lights up one step after the other ("See how it works"). */
  touring: boolean;
  onTourEnd: () => void;
  /** A step was pressed; counted from 1. */
  onPick: (step: number) => void;
}

/** "How it works": the four steps, which follow the visitor through the sample ad. */
export function Workflow({ ref, reached, touring, onTourEnd, onPick }: WorkflowProps) {
  const { t } = useTranslation();
  return (
    <section ref={ref} id="how" className={page.section} aria-labelledby="how-title">
      <SectionHead id="how-title" eyebrow={t("how.eyebrow")} title={t("how.title")}>
        <p>{t("how.sub")}</p>
      </SectionHead>
      <ol className={styles.steps} data-touring={touring || undefined}>
        {ICONS.map((Icon, index) => (
          <Fragment key={index}>
            {index > 0 ? (
              <li className={styles.arrow} aria-hidden="true">
                <ArrowRight />
              </li>
            ) : null}
            <li>
              <button
                type="button"
                className={styles.step}
                aria-current={index === reached ? "step" : undefined}
                onClick={() => {
                  onPick(index + 1);
                }}
                onAnimationEnd={index === ICONS.length - 1 ? onTourEnd : undefined}
              >
                <span className={styles.icon}>
                  <Icon aria-hidden="true" />
                  {index < reached ? <Check aria-hidden="true" className={styles.done} /> : null}
                </span>
                <strong>{t(`s${String(index + 1)}.t`)}</strong>
                <span>{t(`s${String(index + 1)}.d`)}</span>
              </button>
            </li>
          </Fragment>
        ))}
      </ol>
    </section>
  );
}
