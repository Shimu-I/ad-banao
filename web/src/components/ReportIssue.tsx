import { useEffect, useRef, useState } from "react";

import { apiBase } from "@/lib/auth";
import css from "./reportIssue.css?raw";

const WORDS = {
  en: {
    aria: "Report a problem",
    title: "Report a problem",
    help: "Something not working in the ad maker? Tell us what happened. It goes straight to the AdBanao team.",
    place: "What went wrong? What did you press?",
    send: "Send report",
    cancel: "Close",
    thanks: "Thank you. We received your report and will look into it. Our answer will appear under your bell.",
    short: "Please write a few words about the problem.",
    fail: "Could not send. Check your connection and try again.",
  },
  bn: {
    aria: "সমস্যা জানান",
    title: "সমস্যা জানান",
    help: "বিজ্ঞাপন বানাতে কোনো সমস্যা হচ্ছে? কী হয়েছে লিখুন। এটি সরাসরি AdBanao টিমের কাছে যাবে।",
    place: "কী ভুল হয়েছে? আপনি কী চেপেছিলেন?",
    send: "রিপোর্ট পাঠান",
    cancel: "বন্ধ করুন",
    thanks: "ধন্যবাদ। আপনার রিপোর্ট পেয়েছি, আমরা দেখব। আমাদের উত্তর ঘণ্টার আইকনের নিচে দেখতে পাবেন।",
    short: "সমস্যাটি নিয়ে কয়েকটি শব্দ লিখুন।",
    fail: "পাঠানো যায়নি। সংযোগ দেখে আবার চেষ্টা করুন।",
  },
};

/**
 * The round "report a problem" button at the bottom left of the ad maker, and the small form it opens.
 * The report goes to the admins (they see it under their bell and on the Reports page).
 */
export function ReportIssue({ page = "create", lang = "en" }: { page?: string; lang?: "en" | "bn" }) {
  const w = WORDS[lang];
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
    if (text.trim().length < 5) return setError(w.short);
    setBusy(true);
    setError("");
    try {
      const res = await fetch(apiBase() + "/reports", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text.trim(), page }),
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
        setError(typeof body?.detail === "string" ? body.detail : w.fail);
        return;
      }
      setText("");
      setDone(true);
    } catch {
      setError(w.fail);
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
        aria-label={w.aria}
        title={w.aria}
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
            aria-label={w.title}
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.key === "Escape" && close()}
          >
            <h2>{w.title}</h2>
            {done ? (
              <p role="status" data-testid="report-thanks">
                {w.thanks}
              </p>
            ) : (
              <>
                <p>{w.help}</p>
                <textarea
                  ref={box}
                  data-testid="report-text"
                  maxLength={2000}
                  value={text}
                  placeholder={w.place}
                  onChange={(e) => setText(e.target.value)}
                />
                <p className="rp-err" role="alert" data-testid="report-error">
                  {error}
                </p>
              </>
            )}
            <div className="rp-row">
              <button type="button" onClick={close}>
                {w.cancel}
              </button>
              {!done && (
                <button type="button" className="go" disabled={busy} onClick={send} data-testid="report-send">
                  {w.send}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
