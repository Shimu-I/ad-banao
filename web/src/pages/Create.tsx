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
import {
  canRedo,
  canUndo,
  CURRENCIES,
  digits,
  FIELDS,
  isExtra,
  isText,
  MAX_UNDO,
  MissingLettersNotice,
  PIECES,
  RenderSpecGate,
  SHORT,
  SYM,
  type EditorAction,
  type RenderSpec,
} from "@/features/editor";
import { go } from "@/shared/lib/nav";
import { knownUser, logout, me, type User } from "@/features/auth";
import { API_BASE } from "@/shared/api/client";
import { usePageChrome } from "@/legacy/usePageChrome";
import css from "@/legacy/pages/create.css?raw";
import { PLATFORMS } from "@/legacy/pages/postText";
import { makeEditor, type Editor, type FormField } from "./create/editor";
import { CreateGuide } from "./create/CreateGuide";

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

/** The product photo in the form, or a drawn stand-in before there is one. */
function PhotoArt({ ed }: { ed: Editor }) {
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
  return (
    <img
      src={s.cutKept || s.photoUrl}
      alt="Your product photo"
      draggable={false}
      style={{ width: "100%", height: "100%", objectFit: "cover" }}
    />
  );
}

const CORNERS = ["tl", "tr", "bl", "br"] as const;
const cornerCursor = (c: string) => (c === "tl" || c === "br" ? "nwse-resize" : "nesw-resize");

const templateOf = (spec: RenderSpec, key: string) => spec.templates.find((t) => t.key === key) ?? spec.templates[0];

/** The server's picture of the ad, with a see-through handle over each piece to select, move, resize and type in it. */
function AdCanvas({ ed, spec }: { ed: Editor; spec: RenderSpec }) {
  const { s } = ed;
  const { design, selected } = s.doc;
  const z = spec.sizes.find((size) => size.key === design.size) ?? spec.sizes[0],
    t = templateOf(spec, design.template),
    r = z.width / z.height;
  const style = {
    "--ar": `${z.width} / ${z.height}`,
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
    const els = design.pieces,
      p = els.photo,
      showPhoto = !p.hidden,
      paper = design.adColour || t.background,
      picture = ed.picture(),
      selPhoto = selected === "photo";
    /** The colours of the words while someone types over the picture. */
    const typing = (k: string, ink: string, ground: string) =>
      ({ "--ink": els[k].color || ink, "--ground": els[k].fill || ground }) as CSSProperties;
    const ed_ = (k: string, text: ReactNode) => (
      <span className="ed" data-ed={k} key={`${k}-${s.editGen}`}>
        {text}
      </span>
    );
    const box = (k: string, children: ReactNode, st: CSSProperties = {}) => {
      const e = els[k],
        on = selected === k;
      if (!e || e.hidden) return null;
      return (
        <div
          key={k}
          data-el={k}
          data-testid={`piece-${k}`}
          tabIndex={0}
          role="button"
          aria-label={`${k}${isText(k) ? ", " + design.words[k] : ""}. Arrow keys move it, Delete hides it.`}
          style={{
            left: `${e.x}%`,
            top: `${e.y}%`,
            width: e.w ? `${e.w}%` : "max-content",
            fontSize: `${e.fs}cqw`,
            ...st,
            ...(on ? { outline: `2px dashed ${t.accent}`, outlineOffset: "5px" } : {}),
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
        {picture ? (
          <img className="cv-pic" data-testid="ad-picture" src={picture} alt="Your ad" draggable={false} />
        ) : (
          <div className="cv-gen" />
        )}
        {showPhoto && (
          <div
            data-photo="1"
            data-testid="piece-photo"
            tabIndex={0}
            role="button"
            aria-label="photo. Arrow keys move it, Delete hides it."
            style={{
              position: "absolute",
              left: `${p.x}%`,
              top: `${p.y}%`,
              width: `${p.w}%`,
              height: `${p.h}%`,
              overflow: "hidden",
              ...(selPhoto
                ? { outline: `3px dashed ${t.accent}`, outlineOffset: "-3px", cursor: "move", touchAction: "none" }
                : {}),
            }}
          >
            {selPhoto &&
              CORNERS.map((c) => (
                <i
                  key={c}
                  className="hd"
                  data-c={c}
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
              style={{ opacity: 0, display: "block", height: "2.6em", maxWidth: "30cqw", objectFit: "contain" }}
            />,
          )}
        {box("headline", ed_("headline", design.words.headline), {
          ...typing("headline", t.text, paper),
          fontWeight: 700,
          lineHeight: 1.15,
        })}
        {box("tagline", ed_("tagline", design.words.tagline), { ...typing("tagline", t.text, paper), lineHeight: 1.3 })}
        {box(
          "price",
          <>
            {orig && <s style={{ fontSize: ".6em", marginRight: ".4em" }}>{SYM[s.form.cur] + digits(orig, s.lang)}</s>}
            {ed_("price", ed.priceStr())}
            <small style={{ fontSize: ".5em", marginLeft: ".4em", fontWeight: 500 }}>{s.form.unit}</small>
          </>,
          { ...typing("price", t.background, t.accent), padding: ".3em .7em", fontWeight: 700 },
        )}
        {box("button", ed_("button", design.words.button), {
          ...typing("button", t.background, t.accent),
          padding: ".5em 1.1em",
          fontWeight: 700,
        })}
        {Object.keys(els)
          .filter(isExtra)
          .map((k) =>
            box(k, ed_(k, design.words[k]), { ...typing(k, t.text, paper), fontWeight: 500, lineHeight: 1.3 }),
          )}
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
      onKeyUp={(e) => ed.keyUp(e.nativeEvent)}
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

function panelOf(ed: Editor, spec: RenderSpec, prev: PanelView): PanelView {
  const { design, selected: sel } = ed.s.doc;
  const photo = design.pieces.photo,
    e = sel ? design.pieces[sel] : undefined,
    tx = !!(sel && e && (isText(sel) || sel === "price")),
    pic = sel === "photo",
    T = templateOf(spec, design.template),
    fillable = sel === "price" || sel === "button";
  return {
    tx,
    pic,
    isP: tx ? sel === "price" : prev.isP,
    fillable: tx ? fillable : prev.fillable,
    delText: !sel ? "" : isExtra(sel) ? "Delete this text" : "Hide " + (PIECES[sel] || "piece").toLowerCase(),
    noSel: !sel,
    size: tx && e ? (e.fs ?? "") : prev.size,
    color: tx && e ? e.color || (fillable ? T.background : T.text) : prev.color,
    fill: tx && e && fillable ? e.fill || T.accent : prev.fill,
    bgColor: design.adColour || T.background,
    bgClear: !!design.adColour,
    ph: pic
      ? {
          w: photo.w ?? "",
          h: photo.h ?? "",
          z: photo.zoom || 1,
          x: photo.fx ?? 50,
          y: photo.fy ?? 50,
        }
      : prev.ph,
    tpOpen: tx,
    phOpen: pic,
    delOpen: !!sel,
  };
}

const LayerList = ({ ed }: { ed: Editor }) => {
  const { s } = ed;
  const { pieces, words } = s.doc.design;
  const keys = [
    ...Object.keys(PIECES).filter((k) => k !== "logo" || s.logoUrl),
    ...Object.keys(pieces).filter(isExtra),
  ];
  return (
    <>
      {keys.map((k) => {
        const e = pieces[k],
          label = PIECES[k] || "Text: " + (words[k] || "").slice(0, 22),
          act = e.hidden ? "Show" : "Hide";
        return (
          <li key={k} className={`${s.doc.selected === k ? "on" : ""}${e.hidden ? " off" : ""}`}>
            <button type="button" className="ly-name" data-pick={k} onClick={() => ed.select(k)}>
              {label}
            </button>
            <button
              type="button"
              className="ly-btn"
              data-vis={k}
              aria-label={`${act} ${label}`}
              title={act}
              onClick={() => ed.dispatch({ type: e.hidden ? "show" : "hide", piece: k })}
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
                onClick={() => ed.dispatch({ type: "remove", piece: k })}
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
  return <RenderSpecGate>{(spec) => <CreatePage spec={spec} />}</RenderSpecGate>;
}

function CreatePage({ spec }: { spec: RenderSpec }) {
  usePageChrome({ title: "Create an ad – AdBanao", css, fonts: FONTS });
  const [, repaint] = useReducer((n: number) => n + 1, 0);
  const [ed] = useState(() => makeEditor(() => repaint(), spec));
  const { s } = ed;
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [user, setUser] = useState<User | null>(() => knownUser());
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

  /* the router let the person in; their name and business fill the form */
  useEffect(() => {
    let live = true;
    me()
      .then((u) => {
        if (!live) return;
        setUser(u);
        setAvatarStamp(u.has_avatar ? Date.now() : null);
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
    window.addEventListener("keydown", ed.shortcut);
    return () => {
      live = false;
      ed.saveIfPending(); // leaving the page must not lose the last change
      ed.dropPreview(); // nobody would see it
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("keydown", ed.shortcut);
    };
  }, [ed, s]);

  /* a newly picked piece opens "Edit the selected piece" and brings it into view */
  useEffect(() => {
    if (s.phase !== "done") return;
    if (s.doc.selected && s.doc.selected !== lastSel.current) {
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
    lastSel.current = s.doc.selected;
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
        go("/next/signin");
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
        avatarUrl: avatarStamp ? `${API_BASE}/users/me/avatar?t=${avatarStamp}` : null,
      }
    : null;

  // While someone types straight into a piece, the ad is left alone: redrawing it would throw the cursor away.
  if (!s.typingIn || !canvasEl.current) canvasEl.current = <AdCanvas ed={ed} spec={spec} />;
  // The piece list and the editing panel change only once an ad exists, as on the old page.
  if (s.phase === "done" && !s.typingIn) {
    panelRef.current = panelOf(ed, spec, panelRef.current);
    layersRef.current = <LayerList ed={ed} />;
  }
  const pv = panelRef.current;
  const done = s.phase === "done";
  const { design, selected: sel } = s.doc;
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
  const slider = (change: (v: number) => EditorAction) => ({
    onInput: (e: { currentTarget: HTMLInputElement }) => ed.dispatch(change(+e.currentTarget.value)),
    onChange: () => {},
    onPointerUp: ed.settle,
    onKeyUp: ed.settle,
  });
  const picker = (change: (v: string) => EditorAction) => ({
    onInput: (e: { currentTarget: HTMLInputElement }) => ed.dispatch(change(e.currentTarget.value)),
    onChange: () => {},
    onBlur: ed.settle,
  });
  const piece = sel ?? "";
  const setWords = (k: string, value: string) => ed.dispatch({ type: "text", piece: k, value, live: true });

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
                  value={sel && pv.tx ? design.words[sel] || "" : ""}
                  onChange={(e) => sel && setWords(sel, e.target.value)}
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
                      {...picker((value) => ({ type: "colour", piece, part: "color", value, live: true }))}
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
                      {...picker((value) => ({ type: "colour", piece, part: "fill", value, live: true }))}
                    />
                  </label>
                  <label className="tp-size">
                    <span>Size</span>{" "}
                    <input
                      id="tpSize"
                      type="range"
                      min={spec.limits.min_font_size}
                      max={spec.limits.max_font_size}
                      step=".1"
                      value={pv.size}
                      {...slider((value) => ({ type: "fontSize", piece, value, live: true }))}
                    />
                  </label>
                </div>
                <button
                  type="button"
                  id="tpClear"
                  className="btn-line sm"
                  onClick={() => ed.dispatch({ type: "standardColours", piece })}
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
                    {...slider((w) => ({ type: "photo", focus: { w }, live: true }))}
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
                    {...slider((h) => ({ type: "photo", focus: { h }, live: true }))}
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
                    {...slider((zoom) => ({ type: "photo", focus: { zoom }, live: true }))}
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
                    {...slider((fx) => ({ type: "photo", focus: { fx }, live: true }))}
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
                    {...slider((fy) => ({ type: "photo", focus: { fy }, live: true }))}
                  />
                </label>
                <button
                  type="button"
                  id="phReset"
                  className="btn-line sm"
                  onClick={() => ed.dispatch({ type: "photoReset" })}
                >
                  Reset photo position
                </button>
                <button
                  type="button"
                  id="phFill"
                  className="btn-line sm"
                  onClick={() => ed.dispatch({ type: "photo", focus: { x: 0, y: 0, w: 100, h: 100 } })}
                >
                  Photo fills the whole ad
                </button>
              </div>
              <button
                type="button"
                id="delSel"
                className="btn-line sm"
                hidden={!pv.delOpen}
                onClick={() => sel && ed.dispatch({ type: isExtra(sel) ? "remove" : "hide", piece: sel })}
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
                    {...picker((value) => ({ type: "adColour", value, live: true }))}
                  />
                </label>
                <button
                  type="button"
                  id="bgColorClear"
                  className="btn-line sm"
                  hidden={!pv.bgClear}
                  onClick={() => ed.dispatch({ type: "adColour", value: null })}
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
                  aria-pressed={design.background === null}
                  title="Plain colour"
                  onClick={() => ed.setBackground(null)}
                >
                  <span className="bg-sw" style={{ background: templateOf(spec, design.template).background }} />
                  Colour
                </button>
                {spec.backgrounds.map((b, i) => (
                  <button
                    type="button"
                    className="bg-opt"
                    data-b={i}
                    key={b.key}
                    aria-pressed={b.key === design.background}
                    title={b.label}
                    onClick={() => ed.setBackground(b.key)}
                  >
                    <span className="bg-sw" style={{ background: `url('${b.image_url}') center/cover` }} />
                    {b.label}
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
                  checked={design.panel}
                  onChange={(e) => ed.dispatch({ type: "panel", on: e.target.checked })}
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
                    value: done ? design.words[k] || "" : "",
                    onChange: (e: { target: { value: string } }) => setWords(k, e.target.value),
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
                  {spec.templates.map((t, i) => (
                    <button
                      type="button"
                      key={t.key}
                      data-t={i}
                      data-testid={`template-${i}`}
                      aria-pressed={t.key === design.template}
                      aria-label={`${t.label} colors`}
                      title={t.label}
                      style={{ background: t.background }}
                      onClick={() => ed.dispatch({ type: "template", template: t.key })}
                    >
                      <b style={{ background: t.accent }} />
                    </button>
                  ))}
                </div>
                <div id="sizes" className="sizes" role="group" aria-label="Size">
                  {spec.sizes.map(({ key: k, width, height }) => (
                    <button
                      type="button"
                      className="chip-btn"
                      key={k}
                      data-s={k}
                      aria-pressed={k === design.size}
                      title={`${width}×${height}`}
                      onClick={() => ed.dispatch({ type: "size", size: k })}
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
                    aria-label={`Undo (up to ${MAX_UNDO})`}
                    aria-keyshortcuts="Control+Z Meta+Z"
                    disabled={!canUndo(s.doc)}
                    onClick={ed.undo}
                  >
                    ↶
                  </button>
                  <button
                    type="button"
                    className="tb"
                    id="redo"
                    data-testid="redo"
                    aria-label={`Redo (up to ${MAX_UNDO})`}
                    aria-keyshortcuts="Control+Y Meta+Y"
                    disabled={!canRedo(s.doc)}
                    onClick={ed.redo}
                  >
                    ↷
                  </button>
                </div>
              </div>
              <div className="cv-wrap">{canvasEl.current}</div>
              <MissingLettersNotice
                spec={spec}
                language={s.lang}
                words={Object.keys(design.words)
                  .filter(isText)
                  .map((k) => design.words[k])}
              />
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
              <p className="hint">
                Drag to move, or use the arrow keys (Shift for bigger steps). Double-click text to edit it. Delete hides
                a piece; Ctrl+Z takes a change back.
              </p>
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
      <ReportIssue />
    </div>
  );
}
