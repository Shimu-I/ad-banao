/** A box over the page asking for the 6-digit code we emailed. It only shows when the server says this
 *  address is not confirmed yet (needs_email_verification). Text is set with textContent, never as HTML. */

import { apiBase, ApiError, errorText } from "./adsApi";

type Doer = (path: string, body?: unknown) => Promise<unknown>;

/** POST to the API as the signed-in person. Throws ApiError with the server's message. */
export function makePost(fetchFn: typeof fetch = (...a) => fetch(...a), base: string = apiBase()): Doer {
  return async (path, body) => {
    const res = await fetchFn(base + path, {
      method: "POST",
      credentials: "include",
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (res.status === 204) return null;
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new ApiError(res.status, (data as { detail?: unknown } | null)?.detail);
    return data;
  };
}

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

const CONFIRMED_KEY = "adbanao.emailConfirmed";

/** True once after a code was accepted, so the page that reloads can say the email is confirmed. */
export function takeConfirmedNotice(storage: Storage = sessionStorage): boolean {
  const on = storage.getItem(CONFIRMED_KEY) === "1";
  storage.removeItem(CONFIRMED_KEY);
  return on;
}

export function showEmailGate(
  user: { email: string },
  opts: { post?: Doer; onDone?: () => void; onSignOut?: () => void; doc?: Document; storage?: Storage } = {},
): HTMLElement {
  const doc = opts.doc ?? document;
  const post = opts.post ?? makePost();
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls = "", text = "") => {
    const n = doc.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  };
  if (!doc.getElementById("eg-style")) {
    const st = el("style");
    st.id = "eg-style";
    st.textContent = STYLE;
    doc.head.appendChild(st);
  }
  const back = el("div", "eg-back");
  back.setAttribute("role", "dialog");
  back.setAttribute("aria-modal", "true");
  back.dataset.testid = "email-gate";
  const card = el("div", "eg-card");
  const input = el("input");
  input.inputMode = "numeric";
  input.maxLength = 6;
  input.autocomplete = "one-time-code";
  input.placeholder = "000000";
  input.setAttribute("aria-label", "6-digit code");
  input.dataset.testid = "email-code";
  const msg = el("div", "eg-msg");
  msg.setAttribute("role", "status");
  msg.dataset.testid = "email-message";
  const go = el("button", "eg-go", "Confirm");
  go.dataset.testid = "email-confirm";
  const again = el("button", "", "Send the code again");
  const out = el("button", "", "Sign out");
  const row = el("div", "eg-row");
  row.append(again, out);
  card.append(
    el("h2", "", "Confirm your email"),
    el("p", "", `We sent a 6-digit code to ${user.email}. It works for 10 minutes.`),
    input,
    go,
    msg,
    row,
  );
  back.appendChild(card);
  doc.body.appendChild(back);

  const say = (text: string, bad = false) => {
    msg.textContent = text;
    msg.className = "eg-msg" + (bad ? " bad" : "");
  };
  input.oninput = () => {
    input.value = input.value.replace(/\D/g, "").slice(0, 6);
  };
  go.onclick = async () => {
    if (!/^\d{6}$/.test(input.value)) return say("Type the 6 digits from the email.", true);
    go.disabled = true;
    try {
      await post("/auth/email/verify", { code: input.value });
      say("Confirmed. Thank you!");
      (opts.storage ?? sessionStorage).setItem(CONFIRMED_KEY, "1");
      back.remove();
      opts.onDone?.();
    } catch (e) {
      say(errorText(e), true);
    } finally {
      go.disabled = false;
    }
  };
  again.onclick = async () => {
    again.disabled = true;
    try {
      await post("/auth/email/send");
      say("A new code is on its way. Check your inbox and spam.");
    } catch (e) {
      say(errorText(e), true);
    } finally {
      again.disabled = false;
    }
  };
  out.onclick = () => opts.onSignOut?.();
  input.focus();
  return back;
}
