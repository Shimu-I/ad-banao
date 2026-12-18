import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";

import type { Lang } from "./copy";
import { bnDigits, EXAMPLES, fmt, OPOS, ORDER, PHOTOS } from "./demo";

type T = (k: string) => string;
const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const shot = (k: string) => PHOTOS[EXAMPLES[k].art];
const op = (k: string) => ({ "--op": OPOS[EXAMPLES[k].art] }) as CSSProperties;

/** "Perfect for every business": one large example picture, its name and words, and the other three to pick. */
export function Showcase({ t, lang, onTry }: { t: T; lang: Lang; onTry: (key: string) => void }) {
  const [sel, setSel] = useState(0);
  const [animate, setAnimate] = useState(false);
  const [n, setN] = useState(0); // counts picks, so each one replays its animations
  // the two stacked pictures: the shown one has "cur", the other takes the next picture
  const [imgs, setImgs] = useState<Array<{ key: string | null; n: number }>>([
    { key: ORDER[0], n: 0 },
    { key: null, n: 0 },
  ]);
  const [front, setFront] = useState(0);
  const [reveal, setReveal] = useState("");
  const root = useRef<HTMLDivElement>(null);
  const frame = useRef<HTMLButtonElement>(null);
  const chip = useRef<HTMLSpanElement>(null);
  const dots = useRef<Array<HTMLButtonElement | null>>([]);
  const reduced = reducedMotion();

  const loc = (v: string | number) => (lang === "bn" ? bnDigits(v) : String(v));
  const pad2 = (v: number) => loc(String(v).padStart(2, "0"));

  // a language change redraws without the animations
  useEffect(() => setAnimate(false), [lang]);

  useEffect(() => {
    const el = root.current;
    if (!el || !("IntersectionObserver" in window) || reducedMotion()) return;
    setReveal(" pre");
    const io = new IntersectionObserver(
      (es) => {
        if (es.some((e) => e.isIntersecting)) {
          setReveal(" in");
          io.disconnect();
        }
      },
      { threshold: 0.15 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const select = (i: number) => {
    if (i === sel) return;
    const back = 1 - front;
    setSel(i);
    setAnimate(true);
    setN((x) => x + 1);
    setImgs((m) => m.map((x, j) => (j === back ? { key: ORDER[i], n: x.n + 1 } : x)));
    setFront(back);
  };
  const go = () => onTry(ORDER[sel]);
  const keys = (e: KeyboardEvent<HTMLDivElement>) => {
    const d =
      e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const next = (sel + d + ORDER.length) % ORDER.length;
    select(next);
    dots.current[next]?.focus();
  };
  // the "Try it" chip follows a mouse pointer
  const follow = (e: { clientX: number; clientY: number }) => {
    if (!matchMedia("(hover: hover) and (pointer: fine)").matches || !frame.current || !chip.current) return;
    const r = frame.current.getBoundingClientRect();
    chip.current.style.transform =
      "translate3d(" + (e.clientX - r.left) + "px," + (e.clientY - r.top) + "px,0) translate(-50%,-50%)";
  };

  const key = ORDER[sel],
    ex = EXAMPLES[key],
    label = t("ex." + key);
  const m = /\s(&|ও)\s/.exec(label);
  const rest = ORDER.map((_, i) => i).filter((i) => i !== sel);

  return (
    <div className={"sh" + reveal} id="exShow" ref={root}>
      {" "}
      <div className="sh-feat">
        {" "}
        <button
          type="button"
          className="sh-frame"
          id="shFrame"
          ref={frame}
          aria-label={t("ex.try") + ": " + label}
          onClick={go}
          onPointerEnter={follow}
          onPointerMove={follow}
        >
          {" "}
          {imgs.map((im, j) => (
            <img
              key={`${j}-${im.n}`}
              className={j === front ? (animate && !reduced && im.n > 0 ? "cur enter" : "cur") : undefined}
              alt=""
              src={im.key ? shot(im.key) : undefined}
              style={im.key ? op(im.key) : undefined}
            />
          ))}{" "}
          <span className="sh-cur" aria-hidden="true" ref={chip}>
            <span>{t("ex.cursor")}</span>
            {" →"}
          </span>{" "}
        </button>{" "}
        <div className={animate ? "sh-plate" : "sh-plate st"} id="shPlate" aria-hidden="true" key={`p${n}`}>
          <span className="sh-pn">{pad2(sel + 1)}</span>
          <span className="sh-pt">
            <small>{t("ex.sample")}</small>
            <b>{ex.name}</b>
            <span>{ex.feature + " · ৳" + loc(fmt(ex.price))}</span>
          </span>
        </div>{" "}
      </div>{" "}
      <div className="sh-info">
        {" "}
        <div className="sh-meta" style={{ "--i": "0" } as CSSProperties} aria-hidden="true">
          {" "}
          <b id="shNum">{pad2(sel + 1)}</b>
          <span className="sh-bar">
            <i id="shBar" style={{ transform: "scaleX(" + (sel + 1) / ORDER.length + ")" }}></i>
          </span>
          <span id="shTot">{pad2(ORDER.length)}</span>{" "}
        </div>{" "}
        <h3 className="sh-title" id="shTitle" style={{ "--i": "1" } as CSSProperties} aria-live="polite">
          <span className={animate ? "in" : "in st"} key={`t${n}`}>
            {m ? (
              <>
                {label.slice(0, m.index) + " "}
                <em>{m[1]}</em>
                {" " + label.slice(m.index + m[0].length)}
              </>
            ) : (
              label
            )}
          </span>
        </h3>{" "}
        <div className="sh-side" style={{ "--i": "2" } as CSSProperties}>
          {" "}
          <p className="sh-desc" id="shDesc" key={`d${animate ? n : "st"}`}>
            {t("ex.d." + key)}
          </p>{" "}
          <div className="sh-act">
            {" "}
            <button type="button" className="btn" id="shTry" onClick={go}>
              {" "}
              <span>{t("ex.try")}</span>
              <svg className="i" aria-hidden="true">
                <use href="#i-arrow" />
              </svg>{" "}
            </button>{" "}
            <div className="sh-idx" id="shIdx" role="group" aria-label={t("ex.idx")} onKeyDown={keys}>
              {ORDER.map((k, i) => (
                <button
                  type="button"
                  className="sh-n"
                  data-i={i}
                  key={k}
                  ref={(el) => {
                    dots.current[i] = el;
                  }}
                  aria-pressed={i === sel}
                  aria-label={t("ex." + k)}
                  onClick={() => select(i)}
                >
                  {pad2(i + 1)}
                </button>
              ))}
            </div>{" "}
          </div>{" "}
        </div>{" "}
      </div>{" "}
      <div className="sh-others" id="shOthers">
        {rest.map((i, s) => {
          const k = ORDER[i];
          return (
            <button
              type="button"
              className={animate && !reduced ? "sh-th sw" : "sh-th"}
              key={`${s}-${n}`}
              style={{ "--k": s } as CSSProperties}
              data-i={i}
              aria-label={t("ex." + k)}
              onClick={() => select(i)}
            >
              <span className="sh-ph" style={op(k)}>
                <img alt="" src={shot(k)} style={op(k)} />
              </span>
              <span className="sh-cap">
                <i>{pad2(i + 1)}</i>
                <b>{t("ex." + k)}</b>
              </span>
            </button>
          );
        })}
      </div>{" "}
    </div>
  );
}
