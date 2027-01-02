import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { findingText } from "@/shared/i18n/serverWords";

import type { Check } from "../adsApi";
import type { Session } from "../session";

const AI_NAMES: Record<string, string> = {
  groq: "Groq",
  gemini: "Gemini",
  openrouter: "OpenRouter",
  cloudflare: "Cloudflare",
};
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

/** The card under the form: who wrote the words, and what the server's check found. Shows nothing when all is well. */
export function StatusCard({ ed }: { ed: Session }) {
  const { t, i18n } = useTranslation();
  const { s } = ed;
  /** The words for a check or a result; the server's own word when it sends one this page does not know. */
  const named = (group: string, word: string) => t(`editor.${group}.${word}`, word);
  /** A passed check says what is fine in words of this page; a problem is the server's finding. */
  const ours = (c: Check) => {
    const key = [`ads.passed.${c.rule ?? ""}`, `ads.passed.${c.module}`].find((one) => i18n.exists(one));
    return i18n.language === "bn" && c.result === "verified" && key ? t(key) : null;
  };
  let note = "",
    noteCls = "ai-note";
  if (s.phase === "done") {
    const ai = s.copySource === "fake" ? t("editor.source.fake") : AI_NAMES[s.copySource];
    noteCls = "ai-note " + (ai ? "on" : "off");
    note = ai
      ? t("editor.source.ai", { name: ai })
      : t(`editor.source.${s.copySource === "mixed" || s.copySource === "you" ? s.copySource : "basic"}`);
  }
  let main: ReactNode;
  if (s.phase !== "done") {
    main = (
      <div className="st-head">
        <span className="st-dot idle">
          <IdleIcon />
        </span>
        {t(s.phase === "generating" ? "editor.status.making" : "editor.status.empty")}
      </div>
    );
  } else {
    // a risky claim can be removed here before the server checks again
    const fixes = ed.localIssues().map((c) => (
      <div className="st-issue" key={c.id}>
        <span>
          <b>{c.t}</b>
          {" " + c.r}
        </span>
        {c.fix && (
          <button type="button" className="btn-line" data-fix="" onClick={ed.fixClaims}>
            {t("editor.claim.fix")}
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
            {t(s.checking ? "editor.status.checking" : "editor.status.draft")}
          </div>
          {fixes}
        </>
      );
    } else {
      const ok = rep.result === "verified",
        title = named("status", rep.result);
      main = (
        <>
          <div className="st-head" data-testid="check-result" data-result={rep.result}>
            <span className={`st-dot ${ok ? "ok" : "warn"}`}>{ok ? <OkIcon /> : <WarnIcon />}</span>
            {rep.current ? title : t("editor.status.old", { result: title })}
          </div>
          {fixes}
          <ul className="st-checks" data-testid="checks">
            {rep.checks.map((c, index) => {
              const found = findingText(c);
              return (
                <li
                  key={index}
                  className={`st-check ${c.result === "verified" ? "ok" : c.blocking ? "stop" : "warn"}`}
                  data-check={c.module}
                  data-result={c.result}
                >
                  <b>{`${named("check", c.module)}: ${named("result", c.result)}${t("editor.stop")}`}</b>{" "}
                  {ours(c) ?? <span lang={found.ours ? undefined : "en"}>{found.message}</span>}
                  {found.suggestion && (
                    <>
                      {" "}
                      <span className="st-sug" lang={found.ours ? undefined : "en"}>
                        {found.suggestion}
                      </span>
                    </>
                  )}
                </li>
              );
            })}
          </ul>
          {rep.current && rep.checks.some((c) => c.fixable) && (
            <a className="btn-line" href={`/ads/${String(rep.ad_id)}`} data-testid="fix-on-ad-page">
              {t("editor.fixThere")}
            </a>
          )}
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
