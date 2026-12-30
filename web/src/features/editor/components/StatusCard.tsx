import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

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
            {rep.checks.map((c) => (
              <li
                key={c.module}
                className={`st-check ${c.result === "verified" ? "ok" : "warn"}`}
                data-check={c.module}
                data-result={c.result}
              >
                <b>{`${named("check", c.module)}: ${named("result", c.result)}${t("editor.stop")}`}</b>{" "}
                {/* the server explains in English; a passed check has words of our own in both languages */}
                {i18n.language === "bn" && c.result === "verified" && i18n.exists(`ads.passed.${c.module}`) ? (
                  t(`ads.passed.${c.module}`)
                ) : (
                  <span lang="en">{c.message}</span>
                )}
                {c.suggestion && (
                  <>
                    {" "}
                    <span className="st-sug" lang="en">
                      {c.suggestion}
                    </span>
                  </>
                )}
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
