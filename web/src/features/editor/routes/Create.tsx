import { useEffect, useReducer, useRef, useState } from "react";
import { Trans, useTranslation } from "react-i18next";

import { currentUser } from "@/features/auth";
import { usePageTitle } from "@/shared/lib/usePageTitle";

import type { RenderSpec } from "../api";
import { BackgroundCard } from "../components/BackgroundCard";
import { CreateGuide } from "../components/CreateGuide";
import { PieceEditor } from "../components/PieceEditor";
import { PieceList } from "../components/PieceList";
import { PostCard } from "../components/PostCard";
import { ProductForm } from "../components/ProductForm";
import { ReportIssue } from "../components/ReportIssue";
import { RenderSpecGate } from "../components/RenderSpecGate";
import { Stage } from "../components/Stage";
import { StatusCard } from "../components/StatusCard";
import { WordsCard } from "../components/WordsCard";
import "../editor.css";
import { smoothly } from "../model";
import { makeSession } from "../session";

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

/** The ad maker at /create: product form, the ad and its editor, its checks, Approve and Download. */
export function Create() {
  return <RenderSpecGate>{(spec) => <CreatePage spec={spec} />}</RenderSpecGate>;
}

function CreatePage({ spec }: { spec: RenderSpec }) {
  const { t } = useTranslation();
  usePageTitle(t("editor.pageTitle"));
  const [, repaint] = useReducer((n: number) => n + 1, 0);
  const [ed] = useState(() =>
    makeSession(() => {
      repaint();
    }, spec),
  );
  const { s } = ed;
  const [guideOpen, setGuideOpen] = useState(false);
  const guideAsked = useRef(false);

  /* the router let the person in; their name and business fill the form */
  useEffect(() => {
    let live = true;
    currentUser()
      .then((u) => {
        if (!live || !u) return;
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
      .catch(() => undefined); // the form starts without a name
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
    <div className="cr-page">
      <main className="cr" id="cr" data-phase={s.phase}>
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
      <ReportIssue />
    </div>
  );
}
