import { ArrowRight } from "lucide-react";
import { useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";
import { Button } from "@/shared/ui";

import { EXAMPLE_KEYS, EXAMPLES, type ExampleKey } from "../adDemo";
import { useReveal } from "../motion";

import styles from "./Examples.module.css";
import { SectionHead } from "./SectionHead";

const STEP_OF_KEY: Partial<Record<string, number>> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

const photoFocus = (key: ExampleKey): CSSProperties => ({ objectPosition: EXAMPLES[key].focus });

/** "Perfect for every business": one large example, its words, and the other three to pick from. */
export function Examples({ onTry }: { onTry: (key: ExampleKey) => void }) {
  const { t, i18n } = useTranslation();
  const [{ shown, before }, setShown] = useState<{ shown: number; before: number | null }>({ shown: 0, before: null });
  const show = useReveal<HTMLDivElement>(0.15);
  const numbers = useRef<(HTMLButtonElement | null)[]>([]);
  const cursor = useRef<HTMLSpanElement>(null);

  const locale = i18n.language === "bn" ? "bn-BD" : "en-IN";
  const twoDigits = (value: number) => value.toLocaleString(locale, { minimumIntegerDigits: 2 });
  const key = EXAMPLE_KEYS[shown];
  const example = EXAMPLES[key];
  const changed = before !== null; // only a pick is animated, not the first look

  const pick = (index: number) => {
    if (index !== shown) setShown({ shown: index, before: shown });
  };
  const tryIt = () => {
    onTry(key);
  };
  const withArrows = (event: KeyboardEvent) => {
    const step = STEP_OF_KEY[event.key];
    if (!step) return;
    event.preventDefault();
    const next = (shown + step + EXAMPLE_KEYS.length) % EXAMPLE_KEYS.length;
    pick(next);
    numbers.current[next]?.focus();
  };
  // The words "Try it" follow the mouse over the picture.
  const follow = (event: PointerEvent<HTMLButtonElement>) => {
    const { left, top } = event.currentTarget.getBoundingClientRect();
    cursor.current?.style.setProperty(
      "translate",
      `${String(event.clientX - left)}px ${String(event.clientY - top)}px`,
    );
  };

  return (
    <section id="examples" className={styles.section} aria-labelledby="examples-title">
      <SectionHead id="examples-title" eyebrow={t("ex.eyebrow")} title={t("ex.title")} />
      <div ref={show} className={styles.show}>
        <div className={styles.feature}>
          <button
            type="button"
            className={styles.frame}
            aria-label={`${t("ex.try")}: ${t(`ex.${key}`)}`}
            onClick={tryIt}
            onPointerMove={follow}
          >
            {before === null ? null : (
              <img src={EXAMPLES[EXAMPLE_KEYS[before]].photo} alt="" style={photoFocus(EXAMPLE_KEYS[before])} />
            )}
            <img
              key={key}
              src={example.photo}
              alt=""
              style={photoFocus(key)}
              className={cn(styles.current, changed && styles.enter)}
            />
            <span ref={cursor} className={styles.cursor} aria-hidden="true">
              <span data-label={`${t("ex.cursor")} →`} />
            </span>
          </button>
          <div key={key} className={cn(styles.plate, changed && styles.rise)} aria-hidden="true">
            <b>{twoDigits(shown + 1)}</b>
            <p>
              <small>{t("ex.sample")}</small>
              <strong>{example.name}</strong>
              {example.feature} · ৳{example.price.toLocaleString(locale)}
            </p>
          </div>
        </div>
        <div className={styles.info}>
          <p className={styles.count} aria-hidden="true">
            <b>{twoDigits(shown + 1)}</b>
            <span>
              <i style={{ transform: `scaleX(${String((shown + 1) / EXAMPLE_KEYS.length)})` }} />
            </span>
            {twoDigits(EXAMPLE_KEYS.length)}
          </p>
          <h3 aria-live="polite">
            <span key={key} className={cn(changed && styles.rise)}>
              {t(`ex.${key}`)}
            </span>
          </h3>
          <div className={styles.side}>
            <p key={key} className={cn(changed && styles.rise)}>
              {t(`ex.d.${key}`)}
            </p>
            <div className={styles.actions}>
              <Button onClick={tryIt}>
                {t("ex.try")}
                <ArrowRight aria-hidden="true" className="size-4" />
              </Button>
              <div className={styles.numbers} role="toolbar" aria-label={t("ex.idx")} onKeyDown={withArrows}>
                {EXAMPLE_KEYS.map((name, index) => (
                  <button
                    key={name}
                    ref={(button) => {
                      numbers.current[index] = button;
                    }}
                    type="button"
                    tabIndex={index === shown ? 0 : -1}
                    aria-pressed={index === shown}
                    title={t(`ex.${name}`)}
                    onClick={() => {
                      pick(index);
                    }}
                  >
                    <span aria-hidden="true">{twoDigits(index + 1)}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
        <div className={styles.others}>
          {EXAMPLE_KEYS.map((name, index) =>
            index === shown ? null : (
              <button
                key={name}
                type="button"
                className={cn(changed && styles.rise)}
                onClick={() => {
                  pick(index);
                }}
              >
                <span className={styles.thumb}>
                  <img src={EXAMPLES[name].photo} alt="" style={photoFocus(name)} />
                </span>
                <small aria-hidden="true">{twoDigits(index + 1)}</small>
                <strong>{t(`ex.${name}`)}</strong>
              </button>
            ),
          )}
        </div>
      </div>
    </section>
  );
}
