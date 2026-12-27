import { useEffect, useRef, useState } from "react";

import { usePageChrome } from "@/legacy/usePageChrome";

import "./hero-new.css";

import bg from "./assets/bg.webp";
import bgDark from "./assets/bg-dark.webp";
import avatar from "./assets/avatar.webp";
import adReady from "@/features/home/assets/ad-ready.webp";
import chart from "@/features/home/assets/chart.webp";
import detailsChecked from "@/features/home/assets/details-checked.webp";
import image from "@/features/home/assets/image.webp";
import megaphone from "@/features/home/assets/megaphone.webp";
import panjabi from "./assets/panjabi.webp";
import frameFlat from "./assets/frame-flat.webp";
import frameTilted from "./assets/frame-tilted.webp";

/**
 * A second hero for the Home page, built next to the current one and not wired into it.
 * Every class starts with "nh-" and every style lives under ".nh-hero", so nothing here can leak into
 * (or be changed by) the styles of other pages. The only way to see it is the /hero-preview route.
 */

const FEATURES = [
  { title: "Easy to Use", text: "Create in just a few steps", icon: "M13 2 4 14h7l-1 8 9-12h-7z" },
  { title: "Smart Verification", text: "Catch errors before publishing", icon: "shield" },
  { title: "Grow Your Business", text: "Better ads, more reach", icon: "chart" },
  { title: "Trusted by Creators", text: "A better way to advertise", icon: "heart" },
];

function FeatureIcon({ kind }: { kind: string }) {
  const common = {
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinejoin: "round",
    strokeLinecap: "round",
  } as const;
  return (
    <svg viewBox="0 0 28 28" width="34" height="34" aria-hidden="true" {...common}>
      {kind === "shield" ? (
        <>
          <path d="M14 3 5 6.5V13c0 6 4 9.5 9 12 5-2.5 9-6 9-12V6.5z" />
          <path d="m9.5 13.5 3.2 3.2 5.8-6" />
        </>
      ) : kind === "chart" ? (
        <>
          <path d="M5 24v-6M11 24v-10M17 24v-14M23 24V6" strokeWidth="3.4" />
          <path d="m4 12 6-5 4 3 8-7" />
        </>
      ) : kind === "heart" ? (
        <path d="M14 24S4 17.5 4 10.5A5.2 5.2 0 0 1 14 8a5.2 5.2 0 0 1 10 2.5C24 17.5 14 24 14 24z" />
      ) : (
        <path d="M16 2 6 15h7l-2 11 11-14h-7z" />
      )}
    </svg>
  );
}

// The frame pictures: the tilted one is 1512 x 1040 and the straight one is 1672 x 941. The card box has the
// tilted picture's shape; the straight picture is fitted across its width and centred in it.
const W = 1512;
const H = 1040;
const FLAT_SCALE = W / 1672;
const FLAT_TOP = (H - 941 * FLAT_SCALE) / 2;
// where the opening sits in the straight frame, as fractions of the card box
const FLAT = {
  x: (122 * FLAT_SCALE) / W,
  y: (40 * FLAT_SCALE + FLAT_TOP) / H,
  w: (1427 * FLAT_SCALE) / W,
  h: (853 * FLAT_SCALE) / H,
};
// the four corners (top-left, top-right, bottom-right, bottom-left) of the opening in the tilted frame picture
const TILT_LEFT: Array<[number, number]> = [
  [112 / W, 160 / H],
  [1311 / W, 29 / H],
  [1455 / W, 910 / H],
  [114 / W, 983 / H],
];
// mirrored, for a frame that leans the other way
const TILT_RIGHT: Array<[number, number]> = [
  [1 - TILT_LEFT[1]![0], TILT_LEFT[1]![1]],
  [1 - TILT_LEFT[0]![0], TILT_LEFT[0]![1]],
  [1 - TILT_LEFT[3]![0], TILT_LEFT[3]![1]],
  [1 - TILT_LEFT[2]![0], TILT_LEFT[2]![1]],
];

/** The matrix3d that bends a w x h rectangle onto four corner points (a perspective fit). */
function quadMatrix(w: number, h: number, q: Array<[number, number]>): string {
  const src: Array<[number, number]> = [
    [0, 0],
    [w, 0],
    [w, h],
    [0, h],
  ];
  const m: number[][] = [];
  const b: number[] = [];
  src.forEach(([x, y], i) => {
    const [u, v] = q[i]!;
    m.push([x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]);
    b.push(u, v);
  });
  // Gauss elimination on the 8 x 8 system
  for (let c = 0; c < 8; c++) {
    let p = c;
    for (let r = c + 1; r < 8; r++) if (Math.abs(m[r]![c]!) > Math.abs(m[p]![c]!)) p = r;
    [m[c], m[p]] = [m[p]!, m[c]!];
    [b[c], b[p]] = [b[p]!, b[c]!];
    for (let r = c + 1; r < 8; r++) {
      const f = m[r]![c]! / m[c]![c]!;
      for (let k = c; k < 8; k++) m[r]![k]! -= f * m[c]![k]!;
      b[r]! -= f * b[c]!;
    }
  }
  const x = Array.from<number>({ length: 8 }).fill(0);
  for (let r = 7; r >= 0; r--) {
    let sum = b[r]!;
    for (let k = r + 1; k < 8; k++) sum -= m[r]![k]! * x[k]!;
    x[r] = sum / m[r]![r]!;
  }
  const [a, bb, c, d, e, f, g, hh] = x as [number, number, number, number, number, number, number, number];
  return `matrix3d(${a},${d},0,${g},${bb},${e},0,${hh},0,0,1,0,${c},${f},0,1)`;
}

interface HeroNewProps {
  /** On the Home page: the page's own header is above, so the hero leaves out its mock nav pill. */
  embedded?: boolean;
  /** On the Home page the hero follows the page's theme; on its own it has its own toggle. */
  dark?: boolean;
  onTry?: () => void;
  onTour?: () => void;
  /** Which way the frame leans at rest. "right" is the tilted picture mirrored. */
  tilt?: "left" | "right";
}

export function HeroNew({ embedded = false, dark: darkProp, onTry, onTour, tilt = "left" }: HeroNewProps = {}) {
  const tabletRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  // Put the app window in the tilted frame at rest: bend it onto the frame's four corners (recomputed on resize).
  useEffect(() => {
    const tablet = tabletRef.current;
    const content = contentRef.current;
    if (!tablet || !content) return;
    const fit = () => {
      const tw = tablet.clientWidth;
      const th = tablet.clientHeight;
      const cw = FLAT.w * tw;
      const ch = FLAT.h * th;
      const ox = FLAT.x * tw;
      const oy = FLAT.y * th;
      const q = (tilt === "right" ? TILT_RIGHT : TILT_LEFT).map(
        ([x, y]) => [x * tw - ox, y * th - oy] as [number, number],
      );
      content.style.setProperty("--nh-rest", quadMatrix(cw, ch, q));
    };
    fit();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(fit);
    ro.observe(tablet);
    return () => ro.disconnect();
  }, [tilt]);

  // One horizontal 360° turn of the card on the first scroll (or after half a second): the same turn,
  // length and easing as the card in the current hero. While it turns the card sits flat.
  useEffect(() => {
    const card = cardRef.current;
    const tablet = tabletRef.current;
    if (!card || !tablet) return;
    let done = false;
    const events = ["scroll", "wheel", "touchmove", "keydown"];
    const flip = () => {
      if (done) return;
      const r = card.getBoundingClientRect();
      if (r.bottom < 0 || r.top > innerHeight) return;
      done = true;
      events.forEach((ev) => window.removeEventListener(ev, flip, true));
      if (matchMedia("(prefers-reduced-motion: reduce)").matches || typeof card.animate !== "function") return;
      tablet.classList.add("nh-spin");
      const turn = card.animate(
        [{ transform: "perspective(1600px) rotateY(0deg)" }, { transform: "perspective(1600px) rotateY(360deg)" }],
        { duration: 1400, easing: "ease-in-out" },
      );
      turn.onfinish = () => tablet.classList.remove("nh-spin");
      turn.oncancel = () => tablet.classList.remove("nh-spin");
    };
    events.forEach((ev) => window.addEventListener(ev, flip, { passive: true, capture: true }));
    const timer = setTimeout(flip, 500);
    return () => {
      clearTimeout(timer);
      events.forEach((ev) => window.removeEventListener(ev, flip, true));
    };
  }, []);

  // The hero keeps its own theme state so the toggle never touches the rest of the site.
  const [ownDark, setDark] = useState(() => globalThis.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false);
  const dark = darkProp ?? ownDark;
  return (
    <section
      className={`nh-hero${dark ? " nh-dark" : ""}${embedded ? " nh-embedded" : ""}`}
      data-testid="hero-new"
      style={{ backgroundImage: `url(${dark ? bgDark : bg})` }}
    >
      <div className="nh-inner">
        <div className="nh-nav">
          <a className="nh-brand" href="/next/">
            <span className="nh-logo">a.</span>
            <span className="nh-wordmark">AdBanao</span>
          </a>
          <nav className="nh-links" aria-label="Main">
            <a href="#features">Features</a>
            <a href="#how">How it works</a>
            <a href="#examples">Examples</a>
            <a href="#faq">FAQ</a>
          </nav>
          <div className="nh-nav-end">
            <button type="button" className="nh-lang">
              EN / বাংলা <span aria-hidden="true">⌄</span>
            </button>
            <button
              type="button"
              className="nh-theme"
              aria-label="Toggle theme"
              aria-pressed={dark}
              onClick={() => setDark((d) => !d)}
            >
              <svg
                viewBox="0 0 24 24"
                width="22"
                height="22"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              >
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8" />
              </svg>
            </button>
            <a className="nh-dash" href="/next/dashboard">
              Dashboard
            </a>
            <img className="nh-avatar" src={avatar} alt="" width="48" height="48" />
          </div>
        </div>

        <div className="nh-grid">
          <div className="nh-copy">
            <p className="nh-eyebrow">Your ideas, beautifully advertised.</p>
            <h1 className="nh-title">
              From product details to ads that <em>stand out.</em>
            </h1>
            <p className="nh-lede">
              Bring your product information to life with eye-catching advertisements. Create, customize, and review
              every detail before publishing.
            </p>
            <div className="nh-cta">
              <a
                className="nh-btn"
                id={onTry ? "trySample" : undefined}
                href="/next/create"
                onClick={(e) => {
                  if (!onTry) return;
                  e.preventDefault();
                  onTry();
                }}
              >
                <svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true">
                  <path d="M12 2c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7zM19 15c.3 2 1 2.7 3 3-2 .3-2.7 1-3 3-.3-2-1-2.7-3-3 2-.3 2.7-1 3-3z" />
                </svg>
                Make your first ad now
                <svg
                  viewBox="0 0 24 24"
                  width="20"
                  height="20"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M4 12h15M13 6l6 6-6 6" />
                </svg>
              </a>
              <a
                className="nh-btn nh-btn-line"
                id={onTour ? "seeHow" : undefined}
                href="#how"
                onClick={(e) => {
                  if (!onTour) return;
                  e.preventDefault();
                  onTour();
                }}
              >
                <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true">
                  <path d="M6 3.5v17l14-8.5z" />
                </svg>
                See How It Works
              </a>
            </div>
          </div>

          <div className="nh-stage" aria-label="AdBanao ad maker preview">
            <img className="nh-chip nh-chip-details" src={detailsChecked} alt="Details checked" />
            <img className="nh-chip nh-chip-ready" src={adReady} alt="Ad ready to publish" />
            <img className="nh-chip nh-chip-mega" src={megaphone} alt="" />
            <img className="nh-chip nh-chip-image" src={image} alt="" />
            <img className="nh-chip nh-chip-chart" src={chart} alt="" />

            <div className="nh-tablet" ref={tabletRef}>
              <div className="nh-card" ref={cardRef}>
                <div className="nh-content" ref={contentRef}>
                  <div className="nh-screen">
                    <div className="nh-win-top">
                      <span className="nh-logo nh-logo-s">a.</span>
                      <span className="nh-win-name">AdBanao</span>
                      <span className="nh-win-links">
                        <span>How it works</span>
                        <span>Features</span>
                        <span>FAQ</span>
                      </span>
                      <span className="nh-start">Start free</span>
                    </div>
                    <div className="nh-win-body">
                      <form className="nh-form" onSubmit={(e) => e.preventDefault()}>
                        <h2>Product Details</h2>
                        <label>
                          Product Name
                          <input defaultValue="Classic Panjabi" />
                        </label>
                        <label>
                          Price (৳)
                          <input defaultValue="1299" inputMode="decimal" />
                        </label>
                        <label>
                          Key Feature
                          <input defaultValue="Premium Cotton" />
                        </label>
                        <label>
                          Ad Price
                          <input defaultValue="1299" inputMode="decimal" />
                        </label>
                        <div className="nh-slider" aria-hidden="true">
                          <i />
                        </div>
                        <button type="submit" className="nh-gen">
                          Generate Ad
                        </button>
                      </form>
                      <div
                        className="nh-ad"
                        role="img"
                        aria-label="Classic Panjabi, Premium Cotton, ৳1,299"
                        style={{ backgroundImage: `url(${panjabi})` }}
                      >
                        <div className="nh-ad-fit">
                          <b className="nh-ad-title">Classic Panjabi</b>
                          <span className="nh-ad-feat">Premium Cotton</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                <img
                  className={`nh-frame nh-frame-tilted${tilt === "right" ? " nh-mirror" : ""}`}
                  src={frameTilted}
                  alt=""
                  aria-hidden="true"
                />
                <img className="nh-frame nh-frame-flat" src={frameFlat} alt="" aria-hidden="true" />
              </div>
            </div>
          </div>
        </div>

        <ul className="nh-features">
          {FEATURES.map((f) => (
            <li key={f.title}>
              <FeatureIcon kind={f.icon} />
              <div>
                <b>{f.title}</b>
                <span>{f.text}</span>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function HeroPreview() {
  usePageChrome({ title: "AdBanao – Hero preview", css: "" });
  // /hero-preview?tilt=right shows the mirrored, right-leaning frame
  const tilt = new URLSearchParams(globalThis.location?.search).get("tilt") === "right" ? "right" : "left";
  return <HeroNew tilt={tilt} />;
}
