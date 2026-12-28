import { useEffect, useLayoutEffect, useReducer, useRef, useState } from "react";
import { Trans, useTranslation } from "react-i18next";

import { AppHeader, type HeaderUser } from "@/components/AppHeader";
import { ReportIssue } from "@/components/ReportIssue";
import { knownUser, logout, me, type User } from "@/features/auth";
import css from "@/legacy/pages/create.css?raw";
import { usePageChrome } from "@/legacy/usePageChrome";
import { API_BASE } from "@/shared/api/client";
import { go } from "@/shared/lib/nav";
import type { RenderSpec } from "../api";
import { BackgroundCard } from "../components/BackgroundCard";
import { CreateGuide } from "../components/CreateGuide";
import { PieceEditor } from "../components/PieceEditor";
import { PieceList } from "../components/PieceList";
import { PostCard } from "../components/PostCard";
import { ProductForm } from "../components/ProductForm";
import { RenderSpecGate } from "../components/RenderSpecGate";
import { Stage } from "../components/Stage";
import { StatusCard } from "../components/StatusCard";
import { WordsCard } from "../components/WordsCard";
import { smoothly } from "../model";
import { makeSession } from "../session";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=DM+Sans:wght@400;500;600;700&family=Hind+Siliguri:wght@400;500;600;700&family=Source+Serif+4:wght@500;600;700&display=swap",
];
const GUIDE_KEY = "adbanao-guide-hidden";
/** The cards to jump to, with their names in the locales. */
const JUMPS = [
  ["secProduct", "editor.jump.product"],
  ["secPieces", "editor.jump.pieces"],
  ["secEdit", "editor.jump.edit"],
  ["secLook", "editor.jump.look"],
  ["foldText", "editor.jump.words"],
  ["secPost", "editor.jump.post"],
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

/** The ad maker at /next/create: product form, the ad and its editor, its checks, Approve and Download. */
export function Create() {
  return <RenderSpecGate>{(spec) => <CreatePage spec={spec} />}</RenderSpecGate>;
}

function CreatePage({ spec }: { spec: RenderSpec }) {
  const { t, i18n } = useTranslation();
  usePageChrome({ title: t("editor.pageTitle"), css, fonts: FONTS });
  const [, repaint] = useReducer((n: number) => n + 1, 0);
  const [ed] = useState(() =>
    makeSession(() => {
      repaint();
    }, spec),
  );
  const { s } = ed;
  const [theme, setTheme] = useState<"light" | "dark">(() =>
    (stored("adbanao-theme") ?? stored("theme")) === "dark" ? "dark" : "light",
  );
  const [user, setUser] = useState<User | null>(() => knownUser());
  const [avatarStamp, setAvatarStamp] = useState<number | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const guideAsked = useRef(false);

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
        avatarUrl: avatarStamp ? `${API_BASE}/users/me/avatar?t=${String(avatarStamp)}` : null,
      }
    : null;

  const step = s.approved
    ? { n: 3, what: t("editor.step.download") }
    : s.phase === "done"
      ? { n: 2, what: t("editor.step.check") }
      : { n: 1, what: t("editor.step.product") };
  const jump = (id: string) => {
    const d = document.getElementById(id);
    if (!(d instanceof HTMLDetailsElement)) return;
    d.open = true;
    d.scrollIntoView({
      behavior: smoothly(),
      block: "start",
    });
  };
  return (
    // The old pages sat in a wrapper like this one, and the site's own styles (#root > div > header) reach in through it.
    <div style={{ display: "contents" }}>
      <AppHeader
        current="create"
        user={headerUser}
        onSignOut={() => void signOut()}
        onTheme={switchTheme}
        themeMode={theme}
        siteLinksInMenu={false}
      />

      <main className="wrap cr" id="cr" data-phase={s.phase}>
        <div className="cr-top">
          <div>
            <h1>{t("editor.title")}</h1>
            <p id="stepLine" className="cr-step" aria-live="polite">
              <Trans i18nKey="editor.step" values={step} components={{ b: <b /> }} />
            </p>
            <nav id="jump" className="jump" aria-label={t("editor.jump")}>
              {JUMPS.map(([id, label]) => (
                <button
                  type="button"
                  data-go={id}
                  key={id}
                  onClick={() => {
                    jump(id);
                  }}
                >
                  {t(label)}
                </button>
              ))}
            </nav>
          </div>
          <button
            type="button"
            id="guideBtn"
            className="btn-line sm"
            aria-haspopup="dialog"
            onClick={() => {
              setGuideOpen(true);
            }}
          >
            {t("nav.how")}
          </button>
        </div>
        <div id="banners" role="status">
          {s.aiLimit && <div className="banner warn">{t("editor.aiLimit")}</div>}
        </div>

        <div className="cr-grid">
          <div className="cr-left">
            <ProductForm ed={ed} />

            <StatusCard ed={ed} />

            <PieceList ed={ed} />

            <PieceEditor ed={ed} spec={spec} />

            <BackgroundCard ed={ed} spec={spec} />

            <WordsCard ed={ed} />

            <PostCard ed={ed} />
          </div>

          <Stage ed={ed} spec={spec} />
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
      <ReportIssue lang={i18n.language === "bn" ? "bn" : "en"} />
    </div>
  );
}
