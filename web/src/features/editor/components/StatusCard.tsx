import type { ReactNode } from "react";

import type { Session } from "../session";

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
