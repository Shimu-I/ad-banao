import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useReducer,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactElement,
  type ReactNode,
} from "react";

import { AppHeader, type HeaderUser } from "@/components/AppHeader";
import { ReportIssue } from "@/components/ReportIssue";
import { go } from "@/shared/lib/nav";
import { apiBase, knownUser, logout, requireUser, type User } from "@/lib/auth";
import { usePageChrome } from "@/lib/usePageChrome";
import css from "@/legacy/pages/create.css?raw";
import { EmailGate } from "@/components/EmailGate";
import { takeConfirmedNotice } from "@/lib/emailGate";
import { PLATFORMS } from "@/legacy/pages/postText";
import { makeEditor, type Editor, type FormField } from "./create/editor";
import { CreateGuide } from "./create/CreateGuide";
import {
  BGS,
  CURRENCIES,
  digits,
  FIELDS,
  isExtra,
  isText,
  PIECES,
  SHORT,
  SYM,
  SZ,
  TPL,
  type Piece,
  type Size,
} from "./create/model";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=DM+Sans:wght@400;500;600;700&family=Hind+Siliguri:wght@400;500;600;700&family=Source+Serif+4:wght@500;600;700&display=swap",
];
/** Make a text box exactly as tall as its text. */
function fitBox(t: HTMLTextAreaElement | null) {
  if (!t) return;
  t.style.height = "auto";
  t.style.height = t.scrollHeight + 4 + "px";
}
const GUIDE_KEY = "adbanao-guide-hidden";
const AI_NAMES: Record<string, string> = {
  groq: "Groq",
  gemini: "Gemini",
  openrouter: "OpenRouter",
  cloudflare: "Cloudflare",
  fake: "test stand-in, AI_FAKE",
};
const CHECK_NAMES: Record<string, string> = {
  price: "Price",
  claims: "Claims",
  brand: "Brand",
  integrity: "Photo unchanged",
};
const RESULT_NAMES: Record<string, string> = {
  verified: "passed",
  issue_found: "problem found",
  cannot_verify: "could not be checked",
};
const JUMPS: Array<[string, string]> = [
  ["secProduct", "Basic info"],
  ["secPieces", "Pieces"],
  ["secEdit", "Edit"],
  ["secLook", "Colours & background"],
  ["foldText", "Words"],
  ["secPost", "Post description"],
];

function stored(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function remember(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* no storage: the choice lasts until the page closes */
  }
}
const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T | null;

const OkIcon = () => (
  <svg viewBox="0 0 24 24">
    <path d="M5 12l4 4 10-10" />
  </svg>
);
const WarnIcon = () => (
  <svg viewBox="0 0 24 24">
    <path d="M12 5v8M12 17v.5" />
  </svg>
);
const IdleIcon = () => (
  <svg viewBox="0 0 24 24">
    <path d="M12 6v6l3 2" />
  </svg>
);

/** The product photo inside its frame, moved and zoomed as the user set it, or a drawn stand-in before there is one. */
function PhotoArt({ ed, focus }: { ed: Editor; focus?: Piece }) {
  const { s } = ed;
  if (!s.photoUrl)
    return (
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="xMidYMid slice"
        style={{ width: "100%", height: "100%" }}
        role="img"
        aria-label="Product photo placeholder"
      >
        <rect width="100" height="100" fill="#e9dfc4" />
        <rect y="68" width="100" height="32" fill="#cdb98a" />
        <rect x="40" y="26" width="20" height="46" rx="6" fill="#c8841a" />
        <rect x="45" y="14" width="10" height="14" rx="2" fill="#8a5a10" />
        <rect x="42" y="42" width="16" height="18" rx="2" fill="#f6f0e4" />
        <ellipse cx="50" cy="74" rx="16" ry="3" fill="rgba(0,0,0,.15)" />
      </svg>
    );
  const src = s.cutKept || s.photoUrl;
  if (focus && (focus.fx != null || focus.fy != null || (focus.zoom ?? 0) > 1)) {
    const z = focus.zoom || 1,
      fx = focus.fx ?? 50,
      fy = focus.fy ?? 50;
    return (
      <img
        src={src}
        alt="Your product photo"
        draggable={false}
        style={{
          position: "absolute",
          width: `${z * 100}%`,
          height: `${z * 100}%`,
          left: `${-(z - 1) * fx}%`,
          top: `${-(z - 1) * fy}%`,
          objectFit: "cover",
          objectPosition: `${fx}% ${fy}%`,
        }}
      />
    );
  }
  return (
    <img
      src={src}
      alt="Your product photo"
      draggable={false}
      style={{ width: "100%", height: "100%", objectFit: "cover" }}
    />
  );
}

const CORNERS = ["tl", "tr", "bl", "br"] as const;
const cornerCursor = (c: string) => (c === "tl" || c === "br" ? "nwse-resize" : "nesw-resize");

/** The ad itself, drawn from the editor's pieces. */
function AdCanvas({ ed }: { ed: Editor }) {
  const { s } = ed;
  const z = SZ[s.size],
    t = TPL[s.tpl],
    r = z.w / z.h;
  const style = {
    "--ar": `${z.w} / ${z.h}`,
    "--rr": r,
    "--cw": `max(16rem, calc((100svh / var(--z, 1) - 24rem) * ${r}))`,
    fontFamily: s.lang === "bn" ? "'Hind Siliguri'" : "'DM Sans'",
  } as CSSProperties;

  let inner: ReactNode;
  if (s.phase === "empty") {
    inner = (
      <div className="cv-empty">
        <div>
          <b>Add a photo to start</b>
          <span>Then press “Create my ad”.</span>
        </div>
      </div>
    );
  } else if (s.phase === "generating") {
    inner = (
      <div className="cv-gen">
        <span>Making your ad…</span>
      </div>
    );
  } else {
    const els = s.els,
      p = els.photo,
      showPhoto = !p.hidden,
      bgc = s.bgColor || t.bg,
      wide = (p.w ?? 0) < 100,
      selPhoto = s.sel === "photo";
    const col = (k: string) => els[k].color || t.fg;
    const ed_ = (k: string, text: ReactNode) => (
      <span className="ed" data-ed={k} key={`${k}-${s.editGen}`}>
        {text}
      </span>
    );
    const box = (k: string, children: ReactNode, st: CSSProperties = {}) => {
      const e = els[k],
        on = s.sel === k;
      if (!e || e.hidden) return null;
      return (
        <div
          key={k}
          data-el={k}
          data-testid={`piece-${k}`}
          tabIndex={0}
          role="button"
          aria-label={`${k}${isText(k) ? ", " + s.txt[k] : ""}. Arrow keys move it.`}
          style={{
            left: `${e.x}%`,
            top: `${e.y}%`,
            width: e.w ? `${e.w}%` : "max-content",
            fontSize: `${e.fs}cqw`,
            ...st,
            ...(on ? { outline: `2px dashed ${t.ac}`, outlineOffset: "5px" } : {}),
          }}
        >
          {children}
          {on &&
            CORNERS.map((c) => (
              <i
                key={c}
                className="hd"
                data-c={c}
                style={{
                  [c[1] === "l" ? "left" : "right"]: "-7px",
                  [c[0] === "t" ? "top" : "bottom"]: "-7px",
                  cursor: cornerCursor(c),
                }}
              />
            ))}
        </div>
      );
    };
    const orig = s.form.orig.trim();
    inner = (
      <>
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: !ed.hasBg() ? bgc : `url('${ed.bgUrl()}') center/cover, ${bgc}`,
          }}
        />
        {/* with a picture behind the ad, a soft panel of the colour keeps the words readable (same rule as the server) */}
        {ed.hasBg() && s.panelOn && (
          <div
            style={{
              position: "absolute",
              left: `${wide && showPhoto ? p.x + (p.w ?? 0) : 0}%`,
              top: `${wide ? 0 : showPhoto ? p.y + (p.h ?? 0) : 0}%`,
              right: 0,
              bottom: 0,
              background: `${bgc}e0`,
            }}
          />
        )}
        {showPhoto && (
          <div
            data-photo="1"
            style={{
              position: "absolute",
              left: `${p.x}%`,
              top: `${p.y}%`,
              width: `${p.w}%`,
              height: `${p.h}%`,
              overflow: "hidden",
              ...(selPhoto
                ? { outline: `3px dashed ${t.ac}`, outlineOffset: "-3px", cursor: "move", touchAction: "none" }
                : {}),
            }}
          >
            <PhotoArt ed={ed} focus={p} />
            {selPhoto &&
              CORNERS.map((c) => (
                <i
                  key={c}
                  className="hd"
                  data-pc={c}
                  style={{
                    [c[1] === "l" ? "left" : "right"]: "6px",
                    [c[0] === "t" ? "top" : "bottom"]: "6px",
                    pointerEvents: "auto",
                    cursor: cornerCursor(c),
                    width: "14px",
                    height: "14px",
                  }}
                />
              ))}
          </div>
        )}
        {s.logoUrl &&
          box(
            "logo",
            <img
              src={s.logoUrl}
              alt="Logo"
              style={{ display: "block", height: "2.6em", maxWidth: "30cqw", objectFit: "contain" }}
            />,
          )}
        {box("headline", ed_("headline", s.txt.headline), {
          color: col("headline"),
          fontWeight: 700,
          lineHeight: 1.15,
        })}
        {box("tagline", ed_("tagline", s.txt.tagline), { color: col("tagline"), lineHeight: 1.3 })}
        {box(
          "price",
          <>
            {orig && (
              <s style={{ fontSize: ".6em", opacity: 0.75, marginRight: ".4em" }}>
                {SYM[s.form.cur] + digits(orig, s.lang)}
              </s>
            )}
            {ed_("price", ed.priceStr())}
            <small style={{ fontSize: ".5em", marginLeft: ".4em", fontWeight: 500 }}>{s.form.unit}</small>
          </>,
          {
            background: els.price.fill || t.ac,
            color: els.price.color || t.bg,
            padding: ".3em .7em",
            borderRadius: ".5em",
            fontWeight: 700,
          },
        )}
        {box("button", ed_("button", s.txt.button), {
          background: els.button.fill || t.ac,
          color: els.button.color || t.bg,
          padding: ".5em 1.1em",
          borderRadius: ".6em",
          fontWeight: 700,
        })}
        {Object.keys(els)
          .filter(isExtra)
          .map((k) => box(k, ed_(k, s.txt[k]), { color: col(k), fontWeight: 500, lineHeight: 1.3 }))}
      </>
    );
  }

  return (
    <div
      id="canvas"
      data-testid="ad-canvas"
      className="cv"
      style={style}
      onPointerDown={(e) => ed.pointerDown(e.nativeEvent, e.currentTarget)}
      onPointerMove={(e) => ed.pointerMove(e.nativeEvent)}
      onPointerUp={() => ed.pointerUp()}
      onPointerCancel={() => ed.pointerCancel()}
      onKeyDown={(e) => ed.keyDown(e.nativeEvent)}
    >
      {inner}
    </div>
  );
}

/** The card under the form: who wrote the words, and what the server's check found. Shows nothing when all is well. */
function StatusCard({ ed }: { ed: Editor }) {
  const { s } = ed;
  let note = "",
    noteCls = "ai-note";
  if (s.phase === "done") {
    const ai = AI_NAMES[s.copySource];
    noteCls = "ai-note " + (ai ? "on" : "off");
    note = ai
      ? `✨ The words were written by AI (${ai}).`
      : s.copySource === "mixed"
        ? "✨ Partly written by AI, partly by you."
        : s.copySource === "you"
          ? "The words were edited by you."
          : "AI did not answer, so this is plain text. Press Rewrite to try again.";
  }
  let main: ReactNode;
  if (s.phase !== "done") {
    main = (
      <div className="st-head">
        <span className="st-dot idle">
          <IdleIcon />
        </span>
        {s.phase === "generating" ? "Making your ad…" : "Your ad will appear here"}
      </div>
    );
  } else {
    // a risky claim can be removed here before the server checks again
    const fixes = ed.localIssues().map((c) => (
      <div className="st-issue" key={c.id}>
        <span>
          <b>{c.t + "."}</b>
          {" " + c.r}
        </span>
        {c.fix && (
          <button type="button" className="btn-line" data-fix="" onClick={ed.fixClaims}>
            Fix it
          </button>
        )}
      </div>
    ));
    const rep = s.report;
    if (!rep) {
      main = (
        <>
          <div className="st-head">
            <span className="st-dot idle">
              <IdleIcon />
            </span>
            {s.checking ? "Checking your ad…" : "Draft saved."}
          </div>
          {fixes}
        </>
      );
    } else {
      const ok = rep.result === "verified",
        title =
          (
            {
              verified: "All checks passed",
              issue_found: "Problems found",
              cannot_verify: "Some checks could not be done",
            } as Record<string, string>
          )[rep.result] || "Checked";
      main = (
        <>
          <div className="st-head" data-testid="check-result" data-result={rep.result}>
            <span className={`st-dot ${ok ? "ok" : "warn"}`}>{ok ? <OkIcon /> : <WarnIcon />}</span>
            {title + (rep.current ? "" : " (before your last change)")}
          </div>
          {fixes}
          <ul className="st-checks" data-testid="checks">
            {rep.checks.map((c) => (
              <li
                key={c.module}
                className={`st-check ${c.result === "verified" ? "ok" : "warn"}`}
                data-check={c.module}
                data-result={c.result}
              >
                <b>{`${CHECK_NAMES[c.module] || c.module}: ${RESULT_NAMES[c.result] || c.result}.`}</b>
                {" " + c.message + (c.suggestion ? " " : "")}
                {c.suggestion && <span className="st-sug">{c.suggestion}</span>}
              </li>
            ))}
          </ul>
        </>
      );
    }
  }
  return (
    <div className="cr-card cr-status" id="status" aria-live="polite">
      <p id="aiNote" data-testid="ai-note" className={noteCls}>
        {note}
      </p>
      <div id="statusMain" className="st-main">
        {main}
      </div>
    </div>
  );
}

/** A box of typed chips (features, allowed claims): Enter or a comma adds one, Backspace on an empty box removes one. */
function Chips({
  ed,
  list,
  id,
  inputId,
  label,
}: {
  ed: Editor;
  list: "feat" | "claims";
  id: string;
  inputId: string;
  label: string;
}) {
  const [value, setValue] = useState("");
  const items = ed.s[list];
  const key = (e: ReactKeyboardEvent<HTMLInputElement>) => {
    if ((e.key === "Enter" || e.key === ",") && value.trim()) {
      e.preventDefault();
      if (ed.addChip(list, value.trim())) setValue("");
    } else if (e.key === "Backspace" && !value && items.length) {
      ed.removeChip(list, items.length - 1);
    }
  };
  return (
    <div id={id} className="inp chips">
      {items.map((t, i) => (
        <span className="chip" key={i + ":" + t}>
          {t}
          <button
            type="button"
            data-i={i}
            aria-label={`Remove ${t}`}
            onClick={() => {
              ed.removeChip(list, i);
              byId(inputId)?.focus();
            }}
          >
            ×
          </button>
        </span>
      ))}
      <input
        id={inputId}
        aria-label={label}
        placeholder="Type, then press Enter"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={key}
      />
    </div>
  );
}

const UploadIcon = () => (
  <svg
    className="m-auto mt-5 h-6 w-6 opacity-60"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    viewBox="0 0 24 24"
  >
    <path d="M12 16V5M7 9l5-5 5 5M5 19h14" />
  </svg>
);

/** The panel values shown before any piece was ever picked (the old page filled them in only once an ad existed). */
interface PanelView {
  tx: boolean;
  pic: boolean;
  isP: boolean;
  fillable: boolean;
  delText: string;
  noSel: boolean;
  size: number | string;
  color: string;
  fill: string;
  bgColor: string;
  bgClear: boolean;
  ph: { w: number | string; h: number | string; z: number | string; x: number | string; y: number | string };
  tpOpen: boolean;
  phOpen: boolean;
  delOpen: boolean;
}
const FIRST_PANEL: PanelView = {
  tx: false,
  pic: false,
  isP: false,
  fillable: false,
  delText: "Delete this piece",
  noSel: true,
  size: "",
  color: "#000000",
  fill: "#000000",
  bgColor: "#000000",
  bgClear: false,
  ph: { w: "", h: "", z: "", x: "", y: "" },
  tpOpen: false,
  phOpen: false,
  delOpen: false,
};

function panelOf(ed: Editor, prev: PanelView): PanelView {
  const { s } = ed;
  const sel = s.sel,
    e = sel ? s.els[sel] : undefined,
    tx = !!(sel && e && (isText(sel) || sel === "price")),
    pic = sel === "photo",
    T = TPL[s.tpl],
    fillable = sel === "price" || sel === "button";
  return {
    tx,
    pic,
    isP: tx ? sel === "price" : prev.isP,
    fillable: tx ? fillable : prev.fillable,
    delText: !sel ? "" : isExtra(sel) ? "Delete this text" : "Delete " + (PIECES[sel] || "piece").toLowerCase(),
    noSel: !sel,
    size: tx && e ? (e.fs ?? "") : prev.size,
    color: tx && e ? e.color || (fillable ? T.bg : T.fg) : prev.color,
    fill: tx && e && fillable ? e.fill || T.ac : prev.fill,
    bgColor: s.bgColor || T.bg,
    bgClear: !!s.bgColor,
    ph: pic
      ? {
          w: s.els.photo.w ?? "",
          h: s.els.photo.h ?? "",
          z: s.els.photo.zoom || 1,
          x: s.els.photo.fx ?? 50,
          y: s.els.photo.fy ?? 50,
        }
      : prev.ph,
    tpOpen: tx,
    phOpen: pic,
    delOpen: !!sel,
  };
}

const LayerList = ({ ed }: { ed: Editor }) => {
  const { s } = ed;
  const keys = [...Object.keys(PIECES).filter((k) => k !== "logo" || s.logoUrl), ...Object.keys(s.els).filter(isExtra)];
  return (
    <>
      {keys.map((k) => {
        const e = s.els[k],
          label = PIECES[k] || "Text: " + (s.txt[k] || "").slice(0, 22),
          act = e.hidden ? "Show" : "Hide";
        return (
          <li key={k} className={`${s.sel === k ? "on" : ""}${e.hidden ? " off" : ""}`}>
            <button type="button" className="ly-name" data-pick={k} onClick={() => ed.select(k)}>
              {label}
            </button>
            <button
              type="button"
              className="ly-btn"
              data-vis={k}
              aria-label={`${act} ${label}`}
              title={act}
              onClick={() => ed.toggleHidden(k)}
            >
              {act}
            </button>
            {isExtra(k) && (
              <button
                type="button"
                className="ly-btn"
                data-del={k}
                aria-label={`Delete ${label}`}
                title="Delete"
                onClick={() => ed.removePiece(k)}
              >
                ✕
              </button>
            )}
          </li>
        );
      })}
    </>
  );
};

/** The ad maker at /next/create: product form, the ad and its editor, its checks, Approve and Download. */
export function Create() {
  usePageChrome({ title: "Create an ad – AdBanao", css, fonts: FONTS });
  const [, repaint] = useReducer((n: number) => n + 1, 0);
  const [ed] = useState(() => makeEditor(() => repaint()));
  const { s } = ed;
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [user, setUser] = useState<User | null>(() => knownUser());
  const [gateEmail, setGateEmail] = useState<string | null>(null); // set when the server wants the emailed code
  const [avatarStamp, setAvatarStamp] = useState<number | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const guideAsked = useRef(false);
  const canvasEl = useRef<ReactElement | null>(null);
  const panelRef = useRef<PanelView>(FIRST_PANEL);
  const layersRef = useRef<ReactElement | null>(null);
  const lastSel = useRef<string | null>(null);
  const postRef = useRef<HTMLTextAreaElement>(null);
  const editRef = useRef<HTMLDetailsElement>(null);

  useLayoutEffect(() => {
    document.documentElement.lang = "en";
    setTheme((stored("adbanao-theme") || stored("theme")) === "dark" ? "dark" : "light");
  }, []);
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  /* sign-in guard: only signed-in users can open this page */
  useEffect(() => {
    let live = true;
    requireUser("/next/#signin")
      .then((u) => {
        if (!live) return;
        if (u.needs_email_verification) setGateEmail(u.email); // the server refuses new ads until the address is confirmed
        setUser(u);
        setAvatarStamp(u.has_avatar ? Date.now() : null);
        if (takeConfirmedNotice()) ed.toast("Email confirmed. You can create ads now.");
        if (!s.form.brand) s.form.brand = u.business_name || u.display_name || "";
        ed.loadExtras(); // the post text is not written again here: it waits for the next change, as before
        const wanted = +(new URLSearchParams(location.search).get("ad") || 0);
        if (wanted) void ed.openDraft(wanted);
        if (!guideAsked.current) {
          guideAsked.current = true;
          if (stored(GUIDE_KEY) !== "1") setGuideOpen(true);
        }
        repaint();
      })
      .catch(() => {});
    const hide = () => {
      if (document.hidden) ed.saveIfPending();
    };
    document.addEventListener("visibilitychange", hide);
    return () => {
      live = false;
      document.removeEventListener("visibilitychange", hide);
    };
  }, [ed, s]);

  /* a newly picked piece opens "Edit the selected piece" and brings it into view */
  useEffect(() => {
    if (s.phase !== "done") return;
    if (s.sel && s.sel !== lastSel.current) {
      const se = editRef.current;
      if (se) {
        se.open = true;
        setTimeout(() => {
          try {
            se.scrollIntoView({ behavior: "smooth", block: "center" });
          } catch {
            /* old browsers */
          }
        }, 30);
      }
    }
    lastSel.current = s.sel;
  });

  /* the post box grows with its text */
  const fitPost = () => fitBox(postRef.current);
  useLayoutEffect(fitPost);
  useEffect(() => {
    // the text wraps again once the web fonts arrive, so measure again then
    const fonts = document.fonts;
    let live = true;
    void fonts?.ready.then(() => live && fitPost());
    fonts?.addEventListener?.("loadingdone", fitPost);
    return () => {
      live = false;
      fonts?.removeEventListener?.("loadingdone", fitPost);
    };
    // fitPost only reads the post box
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  // ...and when the box gets wider or narrower (the column settles after the box was first measured)
  const postWidth = useRef<ResizeObserver | null>(null);
  const postBox = useCallback((t: HTMLTextAreaElement | null) => {
    postRef.current = t;
    postWidth.current?.disconnect();
    postWidth.current = null;
    if (!t || typeof ResizeObserver === "undefined") return;
    let w = t.clientWidth;
    postWidth.current = new ResizeObserver(() => {
      if (t.clientWidth === w) return;
      w = t.clientWidth;
      fitBox(t);
    });
    postWidth.current.observe(t);
  }, []);

  const signOut = () =>
    logout()
      .catch(() => {})
      .finally(() => {
        go("/next/#signin");
      });
  const switchTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    remember("adbanao-theme", next);
    remember("theme", next);
  };
  const headerUser: HeaderUser | null = user
    ? {
        initial: (Array.from(user.display_name || user.email)[0] || "U").toUpperCase(),
        name: user.display_name || user.email,
        email: user.email,
        isAdmin: user.role === "admin",
        avatarUrl: avatarStamp ? `${apiBase()}/users/me/avatar?t=${avatarStamp}` : null,
      }
    : null;

  // While someone types straight into a piece, the ad is left alone: redrawing it would throw the cursor away.
  if (!s.typingIn || !canvasEl.current) canvasEl.current = <AdCanvas ed={ed} />;
  // The piece list and the editing panel change only once an ad exists, as on the old page.
  if (s.phase === "done" && !s.typingIn) {
    panelRef.current = panelOf(ed, panelRef.current);
    layersRef.current = <LayerList ed={ed} />;
  }
  const pv = panelRef.current;
  const done = s.phase === "done";
  const sel = s.sel;
  const a = ed.approval();
  const step = s.approved
    ? ["3 of 3", "Approve and download"]
    : done
      ? ["2 of 3", "Check your ad and approve it"]
      : ["1 of 3", "Add your product"];
  const badge =
    s.copySource === "you"
      ? "Edited by you"
      : s.copySource === "basic"
        ? "Basic text"
        : s.copySource === "mixed"
          ? "Partly AI, partly you"
          : "Written by AI";
  const hint = PLATFORMS.find((p) => p.id === s.postPlat)?.hint ?? "";
  const field = (f: FormField) => ({
    value: s.form[f],
    onChange: (e: { target: { value: string } }) => ed.formInput(f, e.target.value),
  });
  const jump = (id: string) => {
    const d = byId<HTMLDetailsElement>(id);
    if (!d) return;
    d.open = true;
    d.scrollIntoView({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
      block: "start",
    });
  };
  const slider = (set: (v: number) => void) => ({
    onInput: (e: { currentTarget: HTMLInputElement }) => {
      const v = +e.currentTarget.value;
      ed.tweak(() => set(v));
    },
    onChange: () => {},
    onPointerUp: ed.settle,
    onKeyUp: ed.settle,
  });
  const picker = (set: (v: string) => void) => ({
    onInput: (e: { currentTarget: HTMLInputElement }) => {
      const v = e.currentTarget.value;
      ed.tweak(() => set(v));
    },
    onBlur: ed.settle,
  });
  const selEl = sel ? s.els[sel] : undefined;

  return (
    // The old pages sat in a wrapper like this one, and the site's own styles (#root > div > header) reach in through it.
    <div style={{ display: "contents" }}>
      <AppHeader
        current="create"
        user={headerUser}
        onSignOut={signOut}
        onTheme={switchTheme}
        themeMode={theme}
        siteLinksInMenu={false}
      />

      <main className="wrap cr" id="cr" data-phase={s.phase}>
        <div className="cr-top">
          <div>
            <h1>Create an ad</h1>
            <p id="stepLine" className="cr-step" aria-live="polite">
              Step <b>{step[0]}</b>
              {` · ${step[1]}`}
            </p>
            <nav id="jump" className="jump" aria-label="Jump to a part of the editor">
              {JUMPS.map(([id, label]) => (
                <button type="button" data-go={id} key={id} onClick={() => jump(id)}>
                  {label}
                </button>
              ))}
            </nav>
          </div>
          <button
            type="button"
            id="guideBtn"
            className="btn-line sm"
            aria-haspopup="dialog"
            onClick={() => setGuideOpen(true)}
          >
            How it works
          </button>
        </div>
        <div id="banners" role="status">
          {s.aiLimit && <div className="banner warn">Free AI limit reached, using basic text.</div>}
        </div>

        <div className="cr-grid">
          <div className="cr-left">
            <details className="cr-card fold" id="secProduct" open>
              <summary>Product info</summary>
              <form id="form" onSubmit={(e) => e.preventDefault()} autoComplete="off">
                <div className="field">
                  <span className="lbl" id="lPhoto">
                    Photo
                  </span>
                  <label
                    id="drop"
                    className="drop"
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      e.preventDefault();
                      ed.takeFile(e.dataTransfer.files[0]);
                    }}
                  >
                    <span id="thumb" className="thumb">
                      {s.hasPhoto ? <PhotoArt ed={ed} /> : <UploadIcon />}
                    </span>
                    <span className="drop-t">
                      <b>Add a photo</b>
                      <small>JPG or PNG</small>
                    </span>
                    <input
                      id="photo"
                      data-testid="photo-input"
                      type="file"
                      accept="image/*"
                      className="sr-only"
                      aria-labelledby="lPhoto"
                      onChange={(e) => ed.takeFile(e.target.files?.[0])}
                    />
                  </label>
                  <div id="cut" className="cut" hidden={!ed.cutShown()}>
                    <button
                      type="button"
                      id="rmBg"
                      className="btn-line sm"
                      hidden={!!(s.cutPend || s.cutKept)}
                      disabled={s.cutBusy}
                      onClick={() => void ed.removeBg()}
                    >
                      Remove background
                    </button>
                    <div id="cutPrev" className="cut-prev" hidden={!s.cutPend}>
                      <img id="cutImg" alt="Your photo with the background removed" src={s.cutPend?.url} />
                      <div className="cut-actions">
                        <button type="button" id="cutKeep" className="btn sm" onClick={ed.cutKeep}>
                          Keep
                        </button>
                        <button type="button" id="cutUndo" className="btn-line sm" onClick={ed.cutUndo}>
                          Undo
                        </button>
                      </div>
                    </div>
                    <button
                      type="button"
                      id="cutRevert"
                      className="btn-line sm"
                      hidden={!s.cutKept}
                      onClick={ed.cutRevert}
                    >
                      Undo remove background
                    </button>
                    <p id="cutMsg" className="sec-t" aria-live="polite">
                      {s.cutMsg}
                    </p>
                  </div>
                </div>
                <div className="field">
                  <label className="lbl" htmlFor="pname">
                    Product name
                  </label>
                  <input
                    id="pname"
                    data-testid="product-name"
                    className="inp"
                    placeholder="e.g. Pure mustard oil"
                    {...field("pname")}
                  />
                </div>
                <div className="row2">
                  <div className="field">
                    <label className="lbl" htmlFor="price">
                      Price
                    </label>
                    <input
                      id="price"
                      data-testid="product-price"
                      inputMode="decimal"
                      className="inp"
                      placeholder="e.g. 285"
                      {...field("price")}
                    />
                  </div>
                  <div className="field">
                    <label className="lbl" htmlFor="cur">
                      Currency
                    </label>
                    <select id="cur" className="inp" {...field("cur")}>
                      {CURRENCIES.map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <details className="more">
                  <summary data-testid="more-options">More options</summary>
                  <div className="more-body">
                    <div className="field">
                      <label className="lbl" htmlFor="brand">
                        Brand
                      </label>
                      <input
                        id="brand"
                        data-testid="brand-name"
                        className="inp"
                        list="brandList"
                        placeholder="Your shop or brand name"
                        autoComplete="off"
                        {...field("brand")}
                      />
                      <datalist id="brandList">
                        {s.brands.map((b, i) => (
                          <option value={b} key={i} />
                        ))}
                      </datalist>
                    </div>
                    <div className="field">
                      <span className="lbl" id="lLogo">
                        Brand logo <small>(shown on the ad)</small>
                      </span>
                      <label className="logo-pick">
                        <span id="logoThumb" className="logo-thumb">
                          {s.logoUrl ? <img src={s.logoUrl} alt="" /> : "+"}
                        </span>
                        <span className="drop-t">
                          <b id="logoName">{s.logoUrl ? "Change your logo" : "Add your logo"}</b>
                          <small>PNG with a clear background looks best</small>
                        </span>
                        <input
                          id="logoIn"
                          type="file"
                          accept="image/png,image/jpeg,image/webp"
                          className="sr-only"
                          aria-labelledby="lLogo"
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            e.target.value = "";
                            void ed.takeLogo(f);
                          }}
                        />
                      </label>
                    </div>
                    <div className="row2">
                      <div className="field">
                        <label className="lbl" htmlFor="orig">
                          Old price <small>(optional)</small>
                        </label>
                        <input id="orig" inputMode="decimal" className="inp" {...field("orig")} />
                      </div>
                      <div className="field">
                        <label className="lbl" htmlFor="unit">
                          Unit
                        </label>
                        <input id="unit" className="inp" placeholder="e.g. 500 g" {...field("unit")} />
                      </div>
                    </div>
                    <div className="field">
                      <span className="lbl" id="lLang">
                        Ad language
                      </span>
                      <div className="seg-row" role="group" aria-labelledby="lLang">
                        <button
                          type="button"
                          className="chip-btn"
                          data-lang="en"
                          aria-pressed={s.lang === "en"}
                          onClick={() => ed.chooseLang("en")}
                        >
                          English
                        </button>
                        <button
                          type="button"
                          className="chip-btn"
                          data-lang="bn"
                          aria-pressed={s.lang === "bn"}
                          style={{ fontFamily: '"Hind Siliguri", sans-serif' }}
                          onClick={() => ed.chooseLang("bn")}
                        >
                          বাংলা
                        </button>
                      </div>
                    </div>
                    <div className="field">
                      <div className="lbl-row">
                        <label className="lbl" htmlFor="featIn">
                          Key features
                        </label>
                        <span id="featCnt" className="sec-t">
                          {`${s.feat.length}/20`}
                        </span>
                      </div>
                      <Chips ed={ed} list="feat" id="feat" inputId="featIn" label="Add a feature, then press Enter" />
                    </div>
                    <div className="field">
                      <label className="lbl" htmlFor="clIn">
                        Claims you allow <small>(the ad may only say these)</small>
                      </label>
                      <Chips
                        ed={ed}
                        list="claims"
                        id="claims"
                        inputId="clIn"
                        label="Add an allowed claim, then press Enter"
                      />
                    </div>
                  </div>
                </details>
                <button
                  id="createBtn"
                  data-testid="create-ad"
                  type="button"
                  className="btn big"
                  onClick={() => void ed.createDraft()}
                >
                  Create my ad
                </button>
                <p className="note">The AI never changes your photo or price.</p>
              </form>
            </details>

            <StatusCard ed={ed} />

            <details className="cr-card fold" id="secPieces" open>
              <summary>Pieces on the ad</summary>
              <p className="sec-t pc-hint">Click a piece to edit it. Hide or delete any piece. Add your own text.</p>
              <ul id="layers" className="layers">
                {layersRef.current}
              </ul>
              <button type="button" id="addText" className="btn-line sm" onClick={ed.addText}>
                + Add text
              </button>
            </details>

            <details className="cr-card fold" id="secEdit" open ref={editRef}>
              <summary>Edit the selected piece</summary>
              <p id="noSel" className="sec-t" hidden={!pv.noSel}>
                Click a piece on the ad or in the list above.
              </p>
              <div id="tpanel" className="tpanel" hidden={!pv.tpOpen}>
                <label className="lbl" htmlFor="tpText" id="tpTextL" hidden={pv.isP}>
                  Text
                </label>
                <input
                  id="tpText"
                  className="inp"
                  aria-label="Text"
                  hidden={pv.isP}
                  value={sel && pv.tx ? s.txt[sel] || "" : ""}
                  onChange={(e) => sel && ed.setText(sel, e.target.value)}
                  onBlur={ed.settle}
                />
                <p id="tpPriceNote" className="sec-t" hidden={!pv.isP}>
                  Change the price in Product info, or double-click it on the ad.
                </p>
                <div className="tp-grid">
                  <label className="tp-size">
                    <span>Text colour</span>{" "}
                    <input
                      id="tpColor"
                      type="color"
                      aria-label="Text colour"
                      className="tp-color"
                      value={pv.color}
                      {...picker((v) => selEl && (selEl.color = v))}
                      onChange={() => {}}
                    />
                  </label>
                  <label className="tp-size" id="tpFillL" hidden={!pv.fillable}>
                    <span>Colour behind it</span>{" "}
                    <input
                      id="tpFill"
                      type="color"
                      aria-label="Colour behind the text"
                      className="tp-color"
                      value={pv.fill}
                      {...picker((v) => selEl && (selEl.fill = v))}
                      onChange={() => {}}
                    />
                  </label>
                  <label className="tp-size">
                    <span>Size</span>{" "}
                    <input
                      id="tpSize"
                      type="range"
                      min="1"
                      max="12"
                      step=".1"
                      value={pv.size}
                      {...slider((v) => selEl && (selEl.fs = v))}
                    />
                  </label>
                </div>
                <button
                  type="button"
                  id="tpClear"
                  className="btn-line sm"
                  onClick={() => {
                    if (!selEl) return;
                    delete selEl.color;
                    delete selEl.fill;
                    ed.edited();
                    ed.commit();
                  }}
                >
                  Use the standard colours
                </button>
              </div>
              <div id="phPanel" className="tpanel" hidden={!pv.phOpen}>
                <label className="tp-size">
                  {"Width "}
                  <input
                    id="phW"
                    type="range"
                    min="10"
                    max="100"
                    step="1"
                    value={pv.ph.w}
                    {...slider((v) => (s.els.photo.w = v))}
                  />
                </label>
                <label className="tp-size">
                  {"Height "}
                  <input
                    id="phH"
                    type="range"
                    min="10"
                    max="100"
                    step="1"
                    value={pv.ph.h}
                    {...slider((v) => (s.els.photo.h = v))}
                  />
                </label>
                <p className="sec-t">Drag the photo on the ad to move it, or use these. Zoom in to show the face.</p>
                <label className="tp-size">
                  {"Zoom "}
                  <input
                    id="phZ"
                    type="range"
                    min="1"
                    max="3"
                    step="0.05"
                    value={pv.ph.z}
                    {...slider((v) => (s.els.photo.zoom = v))}
                  />
                </label>
                <label className="tp-size">
                  {"Left / right "}
                  <input
                    id="phX"
                    type="range"
                    min="0"
                    max="100"
                    step="1"
                    value={pv.ph.x}
                    {...slider((v) => (s.els.photo.fx = v))}
                  />
                </label>
                <label className="tp-size">
                  {"Up / down "}
                  <input
                    id="phY"
                    type="range"
                    min="0"
                    max="100"
                    step="1"
                    value={pv.ph.y}
                    {...slider((v) => (s.els.photo.fy = v))}
                  />
                </label>
                <button
                  type="button"
                  id="phReset"
                  className="btn-line sm"
                  onClick={() => {
                    delete s.els.photo.fx;
                    delete s.els.photo.fy;
                    delete s.els.photo.zoom;
                    ed.edited();
                    ed.commit();
                  }}
                >
                  Reset photo position
                </button>
                <button
                  type="button"
                  id="phFill"
                  className="btn-line sm"
                  onClick={() => {
                    Object.assign(s.els.photo, { x: 0, y: 0, w: 100, h: 100 });
                    ed.edited();
                    ed.commit();
                  }}
                >
                  Photo fills the whole ad
                </button>
              </div>
              <button
                type="button"
                id="delSel"
                className="btn-line sm"
                hidden={!pv.delOpen}
                onClick={() => sel && ed.removePiece(sel)}
              >
                {pv.delText}
              </button>
            </details>

            <details className="cr-card fold" id="secLook">
              <summary>Background</summary>
              <div className="tp-grid">
                <label className="tp-size">
                  <span>Ad colour</span>{" "}
                  <input
                    id="bgColor"
                    type="color"
                    aria-label="Colour of the ad"
                    className="tp-color"
                    value={pv.bgColor}
                    {...picker((v) => (s.bgColor = v))}
                    onChange={() => {}}
                  />
                </label>
                <button
                  type="button"
                  id="bgColorClear"
                  className="btn-line sm"
                  hidden={!pv.bgClear}
                  onClick={() => {
                    s.bgColor = null;
                    ed.edited();
                    ed.commit();
                  }}
                >
                  Use the standard colour
                </button>
              </div>
              <p className="sec-t">This is the colour of the ad itself, including the solid side panel.</p>
              <span className="lbl" id="lBg">
                Background picture
              </span>
              <div id="bgs" className="bgs" role="group" aria-labelledby="lBg">
                <button
                  type="button"
                  className="bg-opt"
                  data-b="-1"
                  aria-pressed={s.bg < 0 && !s.bgAi}
                  title="Plain colour"
                  onClick={() => ed.setBg(-1)}
                >
                  <span className="bg-sw" style={{ background: TPL[s.tpl].bg }} />
                  Colour
                </button>
                {BGS.map((b, i) => (
                  <button
                    type="button"
                    className="bg-opt"
                    data-b={i}
                    key={b.k}
                    aria-pressed={i === s.bg}
                    title={b.n}
                    onClick={() => ed.setBg(i)}
                  >
                    <span className="bg-sw" style={{ background: `url('${b.u}') center/cover` }} />
                    {b.n}
                  </button>
                ))}
              </div>
              <div id="aiBg" className="ai-bg" hidden={!s.aiInfo.available || !done}>
                <span className="lbl" id="lAiBg">
                  Creative background made by AI
                </span>
                <div id="aiMoods" className="post-plats" role="group" aria-labelledby="lAiBg">
                  {s.aiInfo.moods.map((m) => (
                    <button
                      type="button"
                      className="chip-btn"
                      data-mood={m.key}
                      key={m.key}
                      aria-pressed={m.key === s.aiMood}
                      onClick={() => {
                        s.aiMood = m.key;
                        repaint();
                      }}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
                <div className="tp-row">
                  <button
                    type="button"
                    id="aiBgGo"
                    className="btn sm"
                    disabled={s.aiBusy}
                    onClick={() => void ed.paintAiBg()}
                  >
                    {s.aiBusy ? "Painting… this can take a few seconds" : "Paint a background"}
                  </button>
                </div>
                <p id="aiBgNote" className="sec-t">
                  The AI paints only the scene behind your ad. Your photo, words and price are never changed or written
                  by the AI.
                </p>
              </div>
              <label className="chk-row">
                <input
                  type="checkbox"
                  id="panelTog"
                  checked={s.panelOn}
                  onChange={(e) => {
                    s.panelOn = e.target.checked;
                    ed.edited();
                    ed.commit();
                  }}
                />
                {" Solid colour panel behind the words "}
                <small>(when a background picture is used)</small>
              </label>
            </details>

            <details className="cr-card fold" id="foldText" open>
              <summary>Edit the words</summary>
              <div id="texts" className="texts">
                {FIELDS.map(([k, l, area]) => {
                  const props = {
                    id: `f_${k}`,
                    "data-testid": `field-${k}`,
                    className: "inp",
                    disabled: !done,
                    placeholder: done ? "" : "Appears after you create your ad",
                    style: { fontFamily: s.lang === "bn" ? "'Hind Siliguri'" : "" },
                    value: done ? s.txt[k] || "" : "",
                    onChange: (e: { target: { value: string } }) => ed.setText(k, e.target.value),
                    onBlur: ed.settle,
                  };
                  return (
                    <div key={k}>
                      <div className="tx-head">
                        <label htmlFor={`f_${k}`}>{l}</label>
                        <span data-badge="" className="badge">
                          {badge}
                        </span>{" "}
                        <button
                          type="button"
                          className="btn-line"
                          data-regen={k}
                          aria-label={`Regenerate ${l}`}
                          disabled={!done || s.regenBusy === k}
                          onClick={() => void ed.rewrite(k)}
                        >
                          {s.regenBusy === k ? "Writing…" : "Rewrite"}
                        </button>
                      </div>{" "}
                      {area ? <textarea rows={3} {...props} /> : <input {...props} />}
                    </div>
                  );
                })}
              </div>
            </details>

            <details className="cr-card fold" id="secPost" open onToggle={() => repaint()}>
              <summary>Product description for your post</summary>
              <p className="sec-t">
                Written for you from everything you entered. Fill in the details below, then pick where you will post.
                You can change the text.
              </p>
              <div className="post-info">
                <div className="field">
                  <label className="lbl" htmlFor="pVar">
                    Colours / sizes
                  </label>
                  <input
                    id="pVar"
                    className="inp"
                    placeholder="e.g. Red, Blue / S, M, L"
                    value={s.postInfo.variations}
                    onChange={(e) => ed.setPostInfo("variations", e.target.value)}
                  />
                </div>
                <div className="field">
                  <label className="lbl" htmlFor="pDel">
                    Delivery
                  </label>
                  <input
                    id="pDel"
                    className="inp"
                    placeholder="Available all over Bangladesh."
                    value={s.postInfo.delivery}
                    onChange={(e) => ed.setPostInfo("delivery", e.target.value)}
                  />
                </div>
                <div className="field post-wide">
                  <label className="lbl" htmlFor="pOrd">
                    How to order
                  </label>
                  <input
                    id="pOrd"
                    className="inp"
                    placeholder="Inbox us to place your order!"
                    value={s.postInfo.order}
                    onChange={(e) => ed.setPostInfo("order", e.target.value)}
                  />
                </div>
              </div>
              <div id="postPlats" className="post-plats" role="group" aria-label="Where you will post">
                {PLATFORMS.map((p) => (
                  <button
                    type="button"
                    className="chip-btn"
                    data-plat={p.id}
                    key={p.id}
                    aria-pressed={p.id === s.postPlat}
                    onClick={() => ed.setPostPlat(p.id)}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
              <p id="postHint" className="post-hint">
                {hint}
              </p>
              <textarea
                id="postText"
                ref={postBox}
                className="inp post-box"
                rows={10}
                aria-label="Post text"
                data-testid="post-text"
                value={s.postTexts[s.postPlat] || ""}
                onChange={(e) => ed.typePost(e.target.value)}
              />
              <div className="post-actions">
                <button
                  type="button"
                  id="postCopy"
                  className="btn sm"
                  onClick={() => void ed.copyPost(postRef.current)}
                >
                  Copy text
                </button>
                <button type="button" id="postReset" className="btn-line sm" onClick={ed.resetPost}>
                  Write it again from my details
                </button>
              </div>
            </details>
          </div>

          <section className="cr-stage" aria-labelledby="hCanvas">
            <h2 id="hCanvas" className="sr-only">
              Your ad
            </h2>
            <div className="cr-card cr-canvas-card">
              <div className="cr-bar">
                <div id="tpls" className="tpls" role="group" aria-label="Colours">
                  {TPL.map((t, i) => (
                    <button
                      type="button"
                      key={t.n}
                      data-t={i}
                      data-testid={`template-${i}`}
                      aria-pressed={i === s.tpl}
                      aria-label={`${t.n} colors`}
                      title={t.n}
                      style={{ background: t.bg }}
                      onClick={() => ed.setTemplate(i)}
                    >
                      <b style={{ background: t.ac }} />
                    </button>
                  ))}
                </div>
                <div id="sizes" className="sizes" role="group" aria-label="Size">
                  {(Object.entries(SZ) as Array<[Size, (typeof SZ)[Size]]>).map(([k, z]) => (
                    <button
                      type="button"
                      className="chip-btn"
                      key={k}
                      data-s={k}
                      aria-pressed={k === s.size}
                      title={`${z.w}×${z.h}`}
                      onClick={() => ed.setSize(k)}
                    >
                      {SHORT[k]}
                    </button>
                  ))}
                </div>
                <div className="undo">
                  <button
                    type="button"
                    className="tb"
                    id="undo"
                    data-testid="undo"
                    aria-label="Undo (up to 10)"
                    disabled={s.hi <= 0}
                    onClick={ed.undo}
                  >
                    ↶
                  </button>
                  <button
                    type="button"
                    className="tb"
                    id="redo"
                    data-testid="redo"
                    aria-label="Redo (up to 10)"
                    disabled={s.hi >= s.hist.length - 1}
                    onClick={ed.redo}
                  >
                    ↷
                  </button>
                </div>
              </div>
              <div className="cv-wrap">{canvasEl.current}</div>
              <p id="progress" className="progress" hidden={s.progress == null} aria-live="polite">
                {s.progress}
              </p>
              <div className="save-row">
                <p
                  id="saveState"
                  data-testid="save-state"
                  className="sec-t"
                  aria-live="polite"
                  style={s.saveBad ? { color: "#b3261e" } : undefined}
                >
                  {s.saveMsg}
                </p>
                <a
                  id="savedPic"
                  data-testid="saved-picture"
                  className="btn-line sm"
                  href={s.savedPic ?? "#"}
                  target="_blank"
                  rel="noopener"
                  hidden={!s.savedPic}
                >
                  See the saved picture
                </a>
              </div>
              <div className="st-actions">
                <button
                  id="approve"
                  data-testid="approve"
                  type="button"
                  className="btn"
                  disabled={!a.canApprove}
                  onClick={() => void ed.approve()}
                >
                  {s.approved ? "Approved" : s.approving ? "Approving…" : "Approve"}
                </button>
                <button
                  id="export"
                  data-testid="download"
                  type="button"
                  className="btn-line"
                  disabled={!a.canDownload}
                  onClick={() => void ed.download()}
                >
                  {s.exporting ? "Preparing…" : "Download PNG"}
                </button>
              </div>
              <p id="appHint" data-testid="approval-hint" className="sec-t">
                {a.hint}
              </p>
              <p className="hint">Drag to move. Click text to edit. Delete key removes.</p>
            </div>
          </section>
        </div>
      </main>

      <div id="toast" data-testid="toast" className={s.toastOn ? "toast on" : "toast"} role="status" aria-live="polite">
        {s.toast}
      </div>
      <CreateGuide
        open={guideOpen}
        onClose={(never) => {
          remember(GUIDE_KEY, never ? "1" : "0");
          setGuideOpen(false);
        }}
        startHidden={stored(GUIDE_KEY) === "1"}
      />
      {gateEmail && (
        <EmailGate
          email={gateEmail}
          onDone={() => location.reload()}
          onSignOut={() =>
            logout()
              .catch(() => {})
              .finally(() => {
                go("/next/#signin");
              })
          }
        />
      )}
      <ReportIssue />
    </div>
  );
}
