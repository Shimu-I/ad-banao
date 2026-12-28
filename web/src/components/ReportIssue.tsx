import { useEffect, useRef, useState } from "react";

import { serverMessage } from "@/shared/api/apiError";
import { API_BASE } from "@/shared/api/client";
import i18n from "@/shared/i18n";
import css from "./reportIssue.css?raw";

/**
 * The round "report a problem" button at the bottom left of the ad maker, and the small form it opens.
 * The report goes to the admins (they see it under their bell and on the Reports page).
 */
export function ReportIssue({ page = "create", lang = "en" }: { page?: string; lang?: "en" | "bn" }) {
  const t = i18n.getFixedT(lang);
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);
    return () => style.remove();
  }, []);
  useEffect(() => {
    if (open) box.current?.focus();
  }, [open]);

  const close = () => {
    setOpen(false);
    setDone(false);
    setError("");
  };

  const send = async () => {
    if (text.trim().length < 5) return setError(t("report.short"));
    setBusy(true);
    setError("");
    try {
      const res = await fetch(API_BASE + "/reports", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text.trim(), page }),
      });
      if (!res.ok) {
        setError(await serverMessage(res, t("report.fail")));
        return;
      }
      setText("");
      setDone(true);
    } catch {
      setError(t("report.fail"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button
        type="button"
        className="rp-fab"
        data-testid="report-open"
        aria-label={t("report.title")}
        title={t("report.title")}
        onClick={() => setOpen(true)}
      >
        <svg aria-hidden="true" viewBox="0 0 24 24">
          <path d="M5 21V4" />
          <path d="M5 4h11l-2 4 2 4H5" />
        </svg>
      </button>
      {open && (
        <div className="rp-back" onClick={close} role="presentation">
          <div
            className="rp-box"
            role="dialog"
            aria-modal="true"
            aria-label={t("report.title")}
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.key === "Escape" && close()}
          >
            <h2>{t("report.title")}</h2>
            {done ? (
              <p role="status" data-testid="report-thanks">
                {t("report.thanks")}
              </p>
            ) : (
              <>
                <p>{t("report.help")}</p>
                <textarea
                  ref={box}
                  data-testid="report-text"
                  aria-label={t("report.place")}
                  maxLength={2000}
                  value={text}
                  placeholder={t("report.place")}
                  onChange={(e) => setText(e.target.value)}
                />
                <p className="rp-err" role="alert" data-testid="report-error">
                  {error}
                </p>
              </>
            )}
            <div className="rp-row">
              <button type="button" onClick={close}>
                {t("ui.close")}
              </button>
              {!done && (
                <button type="button" className="go" disabled={busy} onClick={send} data-testid="report-send">
                  {t("report.send")}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
