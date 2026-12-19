import { useEffect, useRef, useState } from "react";

import { errorText } from "@/legacy/pages/adsApi";
import { CONFIRMED_KEY, makePost, type Doer } from "@/lib/emailGate";

/** The look of the box: the same rules the old page injected, kept word for word so nothing changes on screen. */
const STYLE = `
.eg-back{position:fixed;inset:0;background:rgba(20,30,25,.55);display:flex;align-items:center;justify-content:center;z-index:9999;padding:16px}
.eg-card{background:#fffdf7;color:#1d2b24;border-radius:16px;max-width:380px;width:100%;padding:24px;box-shadow:0 20px 60px rgba(0,0,0,.35);font:16px/1.4 system-ui,sans-serif}
.eg-card h2{margin:0 0 6px;font-size:22px}
.eg-card p{margin:0 0 14px}
.eg-card input{width:100%;box-sizing:border-box;font-size:28px;letter-spacing:.4em;text-align:center;padding:10px;border:2px solid #b9c9bf;border-radius:10px;background:#fff;color:inherit}
.eg-card button{font:inherit;font-weight:600;padding:10px 16px;border-radius:999px;border:2px solid #1d4a37;cursor:pointer}
.eg-go{background:#1d4a37;color:#fff;width:100%;margin-top:12px}
.eg-row{display:flex;justify-content:space-between;gap:8px;margin-top:10px}
.eg-row button{background:transparent;color:#1d4a37;padding:6px 10px;font-weight:500;border-color:transparent;text-decoration:underline}
.eg-msg{min-height:1.4em;margin-top:10px;font-size:14px}
.eg-msg.bad{color:#b3261e}
`;

export interface EmailGateProps {
  /** the address the code was sent to */
  email: string;
  /** called after the server accepted the code (the page then reloads) */
  onDone?: () => void;
  onSignOut?: () => void;
  /** how to call the API; tests pass their own */
  post?: Doer;
  storage?: Storage;
}

/**
 * A box over the page asking for the 6-digit code we emailed. A page shows it only when the server says the address
 * is not confirmed yet (needs_email_verification).
 */
export function EmailGate({ email, onDone, onSignOut, post, storage }: EmailGateProps) {
  const send = useRef<Doer>(post ?? makePost()).current;
  const input = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [msg, setMsg] = useState<{ text: string; bad: boolean }>({ text: "", bad: false });
  const [confirming, setConfirming] = useState(false);
  const [resending, setResending] = useState(false);
  const [open, setOpen] = useState(true);

  useEffect(() => {
    input.current?.focus();
  }, []);

  const say = (text: string, bad = false) => setMsg({ text, bad });

  const confirm = async () => {
    if (!/^\d{6}$/.test(code)) return say("Type the 6 digits from the email.", true);
    setConfirming(true);
    try {
      await send("/auth/email/verify", { code });
      say("Confirmed. Thank you!");
      (storage ?? sessionStorage).setItem(CONFIRMED_KEY, "1");
      setOpen(false);
      onDone?.();
    } catch (e) {
      say(errorText(e), true);
    } finally {
      setConfirming(false);
    }
  };

  const again = async () => {
    setResending(true);
    try {
      await send("/auth/email/send");
      say("A new code is on its way. Check your inbox and spam.");
    } catch (e) {
      say(errorText(e), true);
    } finally {
      setResending(false);
    }
  };

  if (!open) return null;
  return (
    <>
      <style id="eg-style">{STYLE}</style>
      <div className="eg-back" role="dialog" aria-modal="true" data-testid="email-gate">
        <div className="eg-card">
          <h2>Confirm your email</h2>
          <p>{`We sent a 6-digit code to ${email}. It works for 10 minutes.`}</p>
          <input
            ref={input}
            inputMode="numeric"
            maxLength={6}
            autoComplete="one-time-code"
            placeholder="000000"
            aria-label="6-digit code"
            data-testid="email-code"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
          />
          <button className="eg-go" data-testid="email-confirm" disabled={confirming} onClick={() => void confirm()}>
            Confirm
          </button>
          <div className={"eg-msg" + (msg.bad ? " bad" : "")} role="status" data-testid="email-message">
            {msg.text}
          </div>
          <div className="eg-row">
            <button disabled={resending} onClick={() => void again()}>
              Send the code again
            </button>
            <button onClick={() => onSignOut?.()}>Sign out</button>
          </div>
        </div>
      </div>
    </>
  );
}
