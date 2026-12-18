import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { flushSync } from "react-dom";

import type { Lang } from "./copy";

type T = (k: string) => string;
type K = 1 | 2 | 3 | 4;
interface CardState {
  act: boolean;
  play: boolean; // card 1: the rows slide in
  run: boolean; // card 3: the export bar fills
  done: boolean;
  s: string; // card 2: 0 typing, 1 re-checking, 2 checked again
  typing: boolean;
  val: string | null; // card 2: the price being typed (null: the starting price)
  lg: Lang; // card 4: the language shown
  manual: boolean;
}
const START: CardState = {
  act: false,
  play: false,
  run: false,
  done: false,
  s: "0",
  typing: false,
  val: null,
  lg: "en",
  manual: false,
};
const KEYS: K[] = [1, 2, 3, 4];
const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** "Everything you need before you publish": four cards, each with a small live preview on hover, focus or tap. */
export function Features({ t, lang }: { t: T; lang: Lang }) {
  const [cards, setCards] = useState<Record<K, CardState>>({ 1: START, 2: START, 3: START, 4: START });
  const [fmt, setFmt] = useState(0);
  const [reveal, setReveal] = useState("");
  const stack = useRef<HTMLDivElement>(null);
  const els = useRef<Record<number, HTMLElement | null>>({});
  const timers = useRef<Record<number, Array<ReturnType<typeof setTimeout>>>>({});
  const ptype = useRef("mouse");
  const live = useRef(cards);
  live.current = cards;

  const set = (k: K, patch: Partial<CardState>) => setCards((c) => ({ ...c, [k]: { ...c[k], ...patch } }));
  const later = (k: K, fn: () => void, ms: number) => {
    (timers.current[k] ||= []).push(setTimeout(fn, ms));
  };
  const clear = (k: K) => {
    (timers.current[k] || []).forEach(clearTimeout);
    timers.current[k] = [];
  };

  const reset = (k: K) => {
    if (k === 1) set(1, { play: false });
    else if (k === 2) set(2, { typing: false, s: "0", val: null });
    else if (k === 3) set(3, { run: false, done: false });
    else set(4, { manual: false, lg: "en" });
  };
  const play = (k: K, manual = live.current[4].manual) => {
    const reduced = reducedMotion();
    if (k === 1) {
      // restart the animation: off, a reflow, on
      flushSync(() => set(1, { play: false }));
      void els.current[1]?.offsetWidth;
      set(1, { play: true });
    } else if (k === 2) {
      const v0 = t("fd2.v0"),
        v1 = t("fd2.v1");
      let p = 0;
      while (p < v0.length && p < v1.length && v0[p] === v1[p]) p++;
      const frames: string[] = [];
      for (let i = v0.length; i >= p; i--) frames.push(v0.slice(0, i));
      for (let i = p + 1; i <= v1.length; i++) frames.push(v1.slice(0, i));
      if (reduced) {
        set(2, { s: "2", val: v1 });
        return;
      }
      set(2, { s: "0", typing: true });
      frames.forEach((f, i) => later(2, () => set(2, { val: f }), 260 + i * 80));
      const end = 260 + frames.length * 80;
      later(2, () => set(2, { typing: false, s: "1" }), end + 80);
      later(2, () => set(2, { s: "2" }), end + 900);
    } else if (k === 3) {
      if (reduced) {
        set(3, { run: true, done: true });
        return;
      }
      set(3, { run: false, done: false });
      later(3, () => set(3, { run: true }), 60);
      later(3, () => set(3, { done: true }), 1250);
    } else {
      if (manual) return;
      later(4, () => set(4, { lg: "bn" }), reduced ? 0 : 350);
    }
  };
  const run = (k: K) => {
    clear(k);
    reset(k);
    play(k, false);
  };
  const activate = (k: K) => {
    if (live.current[k].act) return;
    set(k, { act: true });
    run(k);
  };
  const deactivate = (k: K) => {
    if (!live.current[k].act && !timers.current[k]?.length) return;
    set(k, { act: false });
    clear(k);
    reset(k);
  };

  // a tap outside the cards closes them (touch only)
  useEffect(() => {
    const click = (e: MouseEvent) => {
      if (ptype.current !== "mouse" && !(e.target as HTMLElement).closest(".fc")) KEYS.forEach(deactivate);
    };
    document.addEventListener("click", click);
    return () => document.removeEventListener("click", click);
  });

  // previews follow the site language
  const firstLang = useRef(true);
  useEffect(() => {
    if (firstLang.current) {
      firstLang.current = false;
      return;
    }
    KEYS.forEach((k) => {
      const on = live.current[k].act;
      clear(k);
      reset(k);
      if (on) play(k, false);
    });
    // runs on a language change only
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  // the cards rise in once, when they first scroll into view
  useEffect(() => {
    const st = stack.current;
    if (!st || !("IntersectionObserver" in window) || reducedMotion()) return;
    setReveal(" pre");
    const io = new IntersectionObserver(
      (es) => {
        if (es.some((e) => e.isIntersecting)) {
          setReveal(" in");
          io.disconnect();
        }
      },
      { threshold: 0.25 },
    );
    io.observe(st);
    return () => io.disconnect();
  }, []);

  useEffect(
    () => () => KEYS.forEach(clear),
    // timers end with the page
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  const card = (k: K, extra: Partial<Record<string, string>>, children: ReactNode) => {
    const c = cards[k];
    const cls = ["fc", `fc${k}`];
    if (c.act) cls.push("act");
    if (k === 1 && c.play) cls.push("play");
    if (k === 3 && c.run) cls.push("run");
    if (k === 3 && c.done) cls.push("done");
    return (
      <article
        className={cls.join(" ")}
        data-k={k}
        {...extra}
        style={{ "--i": k - 1 } as CSSProperties}
        ref={(el) => {
          els.current[k] = el;
        }}
        onPointerDown={(e) => (ptype.current = e.pointerType || "mouse")}
        onPointerEnter={(e) => e.pointerType === "mouse" && activate(k)}
        onPointerLeave={(e) => e.pointerType === "mouse" && deactivate(k)}
        onFocus={(e) => e.target === e.currentTarget && e.currentTarget.matches(":focus-visible") && activate(k)}
        onBlur={(e) => e.target === e.currentTarget && deactivate(k)}
        onClick={() => {
          if (ptype.current === "mouse") return;
          const was = live.current[k].act;
          KEYS.forEach(deactivate);
          if (!was) activate(k);
        }}
      >
        {children}
      </article>
    );
  };
  // the badge replays the preview
  const replay = (k: K) => (e: { stopPropagation: () => void }) => {
    e.stopPropagation();
    set(k, { act: true });
    run(k);
  };
  const top = (icon: string, n: string) => (
    <div className="fc-top">
      <span className="fc-ic">
        <svg aria-hidden="true">
          <use href={icon} />
        </svg>
      </span>
      <span className="fc-n" aria-hidden="true">
        {n}
      </span>{" "}
    </div>
  );
  const c2 = cards[2],
    c4 = cards[4];
  const pickLang = (l: Lang) => (e: { stopPropagation: () => void }) => {
    e.stopPropagation();
    clear(4);
    set(4, { manual: true, lg: l });
  };

  return (
    <div className={"fstack" + reveal} ref={stack}>
      {" "}
      {card(
        1,
        {},
        <>
          {" "}
          {top("#i-shield", "01")}
          <h3>{t("fb1.t")}</h3> <p>{t("fb1.d")}</p>{" "}
          <div className="fdemo vf" aria-hidden="true">
            {" "}
            <div className="vr" style={{ "--k": "0" } as CSSProperties}>
              {" "}
              <span className="vi">{"✓"}</span>
              <span>{t("fd1.a")}</span>
              <span className="vs">{t("fd1.as")}</span>{" "}
            </div>{" "}
            <div className="vr w" style={{ "--k": "1" } as CSSProperties}>
              {" "}
              <span className="vi">{"!"}</span>
              <span>{t("fd1.b")}</span>
              <span className="vs">{t("fd1.bs")}</span>{" "}
            </div>{" "}
          </div>{" "}
          <button type="button" className="ftag" onClick={replay(1)}>
            <span className="ta">{t("fb1.tag")}</span>
          </button>{" "}
        </>,
      )}{" "}
      {card(
        2,
        { "data-s": c2.s, ...(c2.typing ? { "data-typing": "1" } : {}) },
        <>
          {" "}
          {top("#i-pencil", "02")}
          <h3>{t("fb2.t")}</h3> <p>{t("fb2.d")}</p>{" "}
          <div className="fdemo" aria-hidden="true">
            {" "}
            <div className="ed-r">
              {" "}
              <span className="ed-l">{t("fd2.l")}</span>
              <span className="ed-f">
                <span className="ed-v">{c2.val ?? t("fd2.v0")}</span>
                <i className="caret"></i>
              </span>{" "}
            </div>{" "}
            <div className="ed-s">
              {" "}
              <span className="s0">{t("fd2.h")}</span>
              <span className="s1">
                <b className="dot"></b>
                <span>{t("fd2.r")}</span>
              </span>
              <span className="s2">{t("fd2.ok")}</span>{" "}
            </div>{" "}
          </div>{" "}
          <button type="button" className="ftag" onClick={replay(2)}>
            <span className="ta">{t("fb2.tag")}</span>
          </button>{" "}
        </>,
      )}{" "}
      {card(
        3,
        {},
        <>
          {" "}
          {top("#i-export", "03")}
          <h3>{t("fb3.t")}</h3> <p>{t("fb3.d")}</p>{" "}
          <div className="fdemo">
            {" "}
            <div className="ex-r">
              {" "}
              <span className="ex-l">{t("fd3.l")}</span>
              {["PNG", "JPG"].map((f, i) => (
                <button
                  type="button"
                  className="chip"
                  key={f}
                  aria-pressed={fmt === i}
                  onClick={(e) => {
                    e.stopPropagation();
                    setFmt(i);
                    set(3, { act: true });
                    run(3);
                  }}
                >
                  {f}
                </button>
              ))}{" "}
            </div>{" "}
            <div className="xp" aria-hidden="true">
              <i className="xf"></i>
            </div>{" "}
          </div>{" "}
          <button type="button" className="ftag" onClick={replay(3)}>
            {" "}
            <span className="ta">{t("fb3.tag")}</span>
            <span className="tb">{t("fd3.ok")}</span>{" "}
          </button>{" "}
        </>,
      )}{" "}
      {card(
        4,
        { "data-lg": c4.lg, ...(c4.manual ? { "data-manual": "1" } : {}) },
        <>
          {" "}
          {top("#i-globe", "04")}
          <h3>{t("fb4.t")}</h3> <p>{t("fb4.d")}</p>{" "}
          <div className="fdemo lg" aria-hidden="true">
            {" "}
            <span className="lg-a lg-en">
              <b>{"Classic Panjabi"}</b>
              <small>{"Premium Cotton · ৳1,299"}</small>
            </span>{" "}
            <span className="lg-a lg-bn" lang="bn">
              <b>{"ক্লাসিক পাঞ্জাবি"}</b>
              <small>{"প্রিমিয়াম কটন · ৳১,২৯৯"}</small>
            </span>{" "}
          </div>{" "}
          <div className="fswitch" role="group" aria-label="Demo language">
            {" "}
            <i className="fthumb" aria-hidden="true"></i>
            <button type="button" className="fsw" data-d="bn" aria-pressed={c4.lg === "bn"} onClick={pickLang("bn")}>
              {"বাংলা"}
            </button>
            <button type="button" className="fsw" data-d="en" aria-pressed={c4.lg === "en"} onClick={pickLang("en")}>
              {"English"}
            </button>{" "}
          </div>{" "}
        </>,
      )}{" "}
    </div>
  );
}
