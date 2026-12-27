import { Check, Globe, Pencil, Share, ShieldCheck, TriangleAlert, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

import { prefersLessMotion, useReveal } from "../motion";

import styles from "./FeatureCards.module.css";
import { SectionHead } from "./SectionHead";

/** "Everything you need before you publish": four cards, each with a small preview that plays on hover, focus or tap. */
export function FeatureCards() {
  const { t } = useTranslation();
  const stack = useReveal<HTMLDivElement>(0.25);
  const [format, setFormat] = useState("PNG");
  return (
    <section id="features" className={styles.section} aria-labelledby="features-title">
      <SectionHead id="features-title" eyebrow={t("feat.eyebrow")} title={t("feat.title")}>
        <p>{t("feat.sub")}</p>
      </SectionHead>
      <div ref={stack} className={styles.stack}>
        <FeatureCard number={1} icon={ShieldCheck} tag={t("fb1.tag")}>
          {() => (
            <div className={cn(styles.preview, styles.checks)} aria-hidden="true">
              <p>
                <Check />
                {t("fd1.a")}
                <strong>{t("fd1.as")}</strong>
              </p>
              <p className={styles.warning}>
                <TriangleAlert />
                {t("fd1.b")}
                <strong>{t("fd1.bs")}</strong>
              </p>
            </div>
          )}
        </FeatureCard>
        <FeatureCard number={2} icon={Pencil} tag={t("fb2.tag")}>
          {(playing) => <PriceEdit key={`${String(playing)}-${t("fd2.v0")}`} playing={playing} />}
        </FeatureCard>
        <FeatureCard
          number={3}
          icon={Share}
          tag={
            <>
              <span className={styles.before}>{t("fb3.tag")}</span>
              <span className={styles.after}>{t("fd3.ok")}</span>
            </>
          }
        >
          {() => (
            <div className={styles.preview}>
              <div className={styles.formats}>
                {t("fd3.l")}
                {["PNG", "JPG"].map((name) => (
                  <button
                    key={name}
                    type="button"
                    aria-pressed={format === name}
                    onClick={() => {
                      setFormat(name);
                    }}
                  >
                    {name}
                  </button>
                ))}
              </div>
              <div className={styles.progress} aria-hidden="true">
                <i />
              </div>
            </div>
          )}
        </FeatureCard>
        <FeatureCard number={4} icon={Globe}>
          {(playing) => <LanguagePreview playing={playing} />}
        </FeatureCard>
      </div>
    </section>
  );
}

interface FeatureCardProps {
  number: 1 | 2 | 3 | 4;
  icon: LucideIcon;
  /** The words on the button that plays the preview again. */
  tag?: ReactNode;
  children: (playing: boolean) => ReactNode;
}

function FeatureCard({ number, icon: Icon, tag, children }: FeatureCardProps) {
  const { t } = useTranslation();
  const [playing, setPlaying] = useState(false);
  const card = useRef<HTMLElement>(null);
  const [plays, setPlays] = useState(0); // a new key starts the preview over

  // The preview plays while the card is pointed at or holds the focus. That only decorates the card, so it is listened
  // for here; what a person can really press is the button. A finger has no "leave": a tap beside the card stops it.
  useEffect(() => {
    const element = card.current;
    if (!element) return;
    const play = () => {
      setPlaying(true);
    };
    const leave = (event: PointerEvent) => {
      if (event.pointerType === "mouse") setPlaying(false);
    };
    const outside = (event: Event) => {
      const now = event instanceof FocusEvent ? event.relatedTarget : event.target;
      if (!(now instanceof Node && element.contains(now))) setPlaying(false);
    };
    element.addEventListener("pointerenter", play);
    element.addEventListener("pointerleave", leave);
    element.addEventListener("focusin", play);
    element.addEventListener("focusout", outside);
    document.addEventListener("pointerdown", outside);
    return () => {
      element.removeEventListener("pointerenter", play);
      element.removeEventListener("pointerleave", leave);
      element.removeEventListener("focusin", play);
      element.removeEventListener("focusout", outside);
      document.removeEventListener("pointerdown", outside);
    };
  }, []);

  return (
    <article
      ref={card}
      className={styles.card}
      data-card={number}
      data-playing={playing || undefined}
      style={{ "--order": number - 1 } as CSSProperties}
    >
      <div className={styles.top}>
        <span className={styles.icon}>
          <Icon aria-hidden="true" />
        </span>
        <span className={styles.number} aria-hidden="true">
          0{number}
        </span>
      </div>
      <h3>{t(`fb${String(number)}.t`)}</h3>
      <p className={styles.words}>{t(`fb${String(number)}.d`)}</p>
      <div key={plays} className={styles.play}>
        {children(playing)}
      </div>
      {tag ? (
        <button
          type="button"
          className={styles.tag}
          onClick={() => {
            setPlaying(true);
            setPlays(plays + 1);
          }}
        >
          {tag}
        </button>
      ) : null}
    </article>
  );
}

/** The texts the price box shows while someone types over the end of `from` to make it `to`. */
export function typingFrames(from: string, to: string): string[] {
  let same = 0;
  while (same < from.length && from[same] === to[same]) same++;
  const frames: string[] = [];
  for (let end = from.length; end >= same; end--) frames.push(from.slice(0, end));
  for (let end = same + 1; end <= to.length; end++) frames.push(to.slice(0, end));
  return frames;
}

/** A price that is typed over and checked again while it plays. */
function PriceEdit({ playing }: { playing: boolean }) {
  const { t } = useTranslation();
  const [frames] = useState(() => typingFrames(t("fd2.v0"), t("fd2.v1")));
  // The frames of typing, then "Re-checking" for ten more, then "Checked again".
  const last = frames.length + 10;
  const [at, setAt] = useState(() => (playing && prefersLessMotion() ? last : 0));
  useEffect(() => {
    if (!playing || at >= last) return;
    const timer = setTimeout(
      () => {
        setAt(at + 1);
      },
      at === 0 ? 260 : 80,
    );
    return () => {
      clearTimeout(timer);
    };
  }, [at, last, playing]);

  const typing = playing && at < frames.length;
  const status = at >= last ? "fd2.ok" : at >= frames.length ? "fd2.r" : "fd2.h";
  return (
    <div className={styles.preview} aria-hidden="true">
      <div className={styles.edit}>
        {t("fd2.l")}
        <span data-typing={typing || undefined}>
          {frames[Math.min(at, frames.length - 1)]}
          <i />
        </span>
      </div>
      <p key={status} className={styles.status} data-ok={at >= last || undefined}>
        {t(status)}
      </p>
    </div>
  );
}

/** The same ad in both languages: it changes to Bangla while it plays, until the visitor picks one. */
function LanguagePreview({ playing }: { playing: boolean }) {
  const { t } = useTranslation();
  const [picked, setPicked] = useState<"bn" | "en" | null>(null);
  const shown = picked ?? (playing ? "bn" : "en");
  return (
    <>
      <div className={cn(styles.preview, styles.languages)} data-shown={shown} aria-hidden="true">
        <p lang="en">
          <strong>Classic Panjabi</strong>
          Premium Cotton · ৳1,299
        </p>
        <p lang="bn">
          <strong>ক্লাসিক পাঞ্জাবি</strong>
          প্রিমিয়াম কটন · ৳১,২৯৯
        </p>
      </div>
      <div className={styles.switch} role="group" aria-label={t("home.demoLanguage")} data-shown={shown}>
        {(["bn", "en"] as const).map((language) => (
          <button
            key={language}
            type="button"
            lang={language}
            aria-pressed={shown === language}
            onClick={() => {
              setPicked(language);
            }}
          >
            {language === "bn" ? "বাংলা" : "English"}
          </button>
        ))}
      </div>
    </>
  );
}
