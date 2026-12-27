import { useEffect, useRef, type CSSProperties, type Dispatch } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/shared/ui";

import { missingDetail, type AdDemo as AdDemoState, type AdDemoAction } from "../adDemo";
import { useTurnOnce } from "../motion";

import { AdArt, AdLeaves } from "./adArt";
import styles from "./AdDemo.module.css";

/** Props of {@link AdDemo}. */
export interface AdDemoProps {
  demo: AdDemoState;
  dispatch: Dispatch<AdDemoAction>;
  onGenerate: () => void;
}

const FIELDS = [
  { type: "name", label: "f.name", maxLength: 40 },
  { type: "price", label: "f.price", maxLength: 9 },
  { type: "feature", label: "f.feature", maxLength: 36 },
  { type: "adPrice", label: "f.adprice", maxLength: 9 },
] as const;

/**
 * The small ad maker in the hero: a form, and the ad that follows it. The words on the ad can be edited in place too.
 * Everything stays in the browser. `data-step` marks what each step of "How it works" points at.
 */
export function AdDemo({ demo, dispatch, onGenerate }: AdDemoProps) {
  const { t } = useTranslation();
  const card = useTurnOnce<HTMLDivElement>();
  const inputs = useRef<Partial<Record<string, HTMLInputElement | null>>>({});
  const { value, max } = demo.slider;

  return (
    <div ref={card} className={styles.card} role="group" aria-label={t("home.demo")}>
      <div className={styles.top}>
        <span className={styles.logo} aria-hidden="true">
          a.
        </span>
        <strong aria-hidden="true">AdBanao</strong>
        <a href="/next/signup" className={styles.start}>
          {t("startFree")}
        </a>
      </div>
      <div className={styles.body}>
        <form
          className={styles.form}
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            const missing = missingDetail(demo);
            if (missing) inputs.current[missing]?.focus();
            else onGenerate();
          }}
        >
          <h2>{t("f.title")}</h2>
          {FIELDS.map(({ type, label, maxLength }) => (
            <label key={type}>
              {t(label)}
              <input
                ref={(input) => {
                  inputs.current[type] = input;
                }}
                data-step={type === "name" ? 1 : undefined}
                value={demo[type]}
                maxLength={maxLength}
                inputMode={type === "price" || type === "adPrice" ? "decimal" : undefined}
                autoComplete="off"
                onChange={(event) => {
                  dispatch({ type, value: event.target.value });
                }}
              />
            </label>
          ))}
          <input
            type="range"
            className={styles.slider}
            aria-label={t("home.slider")}
            min={0}
            max={max}
            value={value}
            style={{ "--filled": `${String((value / max) * 100)}%` } as CSSProperties}
            onChange={(event) => {
              dispatch({ type: "slide", value: event.target.valueAsNumber });
            }}
          />
          <Button type="submit" className={styles.generate} loading={demo.busy} data-step={3}>
            {t(demo.busy ? "f.checking" : "f.check")}
          </Button>
        </form>
        <div className={styles.preview}>
          <div className={styles.ad} data-art={demo.art}>
            {demo.art === "panjabi" ? null : (
              <>
                <svg
                  className={styles.leaves}
                  viewBox="0 0 300 312"
                  preserveAspectRatio="xMidYMid slice"
                  aria-hidden="true"
                >
                  <AdLeaves art={demo.art} />
                </svg>
                <div className={styles.product} aria-hidden="true">
                  <AdArt art={demo.art} />
                </div>
              </>
            )}
            <EditableText
              className={styles.name}
              label={t("home.adName")}
              step={2}
              value={demo.name}
              onChange={(text) => {
                dispatch({ type: "name", value: text });
              }}
            />
            <EditableText
              className={styles.feature}
              label={t("home.adFeature")}
              value={demo.feature}
              onChange={(text) => {
                dispatch({ type: "feature", value: text });
              }}
            />
            <EditableText
              className={styles.price}
              label={t("home.adPrice")}
              value={demo.priceTag}
              onChange={(text) => {
                dispatch({ type: "priceTag", value: text });
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

interface EditableTextProps {
  className?: string;
  label: string;
  value: string;
  step?: number;
  onChange: (text: string) => void;
}

/** Words that can be typed over where they stand. Enter finishes; pasted text loses its formatting. */
function EditableText({ className, label, value, step, onChange }: EditableTextProps) {
  const ref = useRef<HTMLDivElement>(null);
  // Written by hand, not by React, and only when it differs: replacing the text would move the cursor while typing.
  useEffect(() => {
    if (ref.current && ref.current.textContent !== value) ref.current.textContent = value;
  }, [value]);
  return (
    <div
      ref={ref}
      className={className}
      contentEditable="plaintext-only"
      role="textbox"
      tabIndex={0}
      aria-label={label}
      spellCheck={false}
      data-step={step}
      onInput={(event) => {
        onChange(event.currentTarget.textContent);
      }}
      onKeyDown={(event) => {
        if (event.key !== "Enter") return;
        event.preventDefault();
        event.currentTarget.blur();
      }}
    />
  );
}
