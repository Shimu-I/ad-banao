import { useCallback, useEffect, useState } from "react";

type Tr = (key: string, vars?: Record<string, string>) => string;
type Api = <T>(method: string, path: string, body?: unknown) => Promise<T>;

interface UserHit {
  id: number;
  email: string;
  display_name: string;
}
interface Sent {
  at: string;
  detail: string;
}

/** The admin's Notifications page: write a message to one user (by email) or to everyone, and see what was sent. */
export function AdminNotify({
  api,
  t,
  toast,
  ago,
  active,
}: {
  api: Api;
  t: Tr;
  toast: (msg: string, bad?: boolean) => void;
  ago: (iso: string) => string;
  active: boolean;
}) {
  const [toAll, setToAll] = useState(true);
  const [email, setEmail] = useState("");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [recent, setRecent] = useState<Sent[]>([]);

  const loadRecent = useCallback(() => {
    api<{ items: Sent[] }>("GET", "/admin/notifications/sent")
      .then((page) => setRecent(Array.isArray(page.items) ? page.items : []))
      .catch(() => {});
  }, [api]);

  useEffect(() => {
    if (active) loadRecent();
    // Look again each time the page is opened; `api` is a new function on every render of the dashboard.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [active]);

  const send = async () => {
    if (!title.trim()) return toast(t("n.needTitle"), true);
    setBusy(true);
    try {
      let userId: number | null = null;
      if (!toAll) {
        const wanted = email.trim().toLowerCase();
        if (!wanted) return toast(t("n.needEmail"), true);
        const found = await api<{ items: UserHit[] }>(
          "GET",
          "/admin/users?per_page=10&q=" + encodeURIComponent(wanted),
        );
        const hit = found.items.find((u) => u.email.toLowerCase() === wanted);
        if (!hit) return toast(t("n.noUser"), true);
        userId = hit.id;
      }
      const res = await api<{ sent: number }>("POST", "/admin/notifications", {
        user_id: userId,
        title: title.trim(),
        body: body.trim(),
      });
      toast(t("n.sentTo", { n: String(res.sent) }));
      setTitle("");
      setBody("");
      loadRecent();
    } catch (e) {
      toast((e as Error).message || t("t.fail"), true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div id="pageNotify" hidden={!active} data-testid="notify-page">
      <section className="card notify">
        <h2>{t("n.heading")}</h2>
        <p className="note">{t("n.help")}</p>
        <div className="notify-to" role="radiogroup" aria-label={t("n.to")}>
          <label>
            <input type="radio" name="nto" checked={toAll} onChange={() => setToAll(true)} data-testid="notify-all" />{" "}
            {t("n.everyone")}
          </label>
          <label>
            <input type="radio" name="nto" checked={!toAll} onChange={() => setToAll(false)} data-testid="notify-one" />{" "}
            {t("n.one")}
          </label>
        </div>
        {!toAll && (
          <label className="notify-f">
            <span>{t("n.email")}</span>
            <input
              type="email"
              value={email}
              maxLength={254}
              onChange={(e) => setEmail(e.target.value)}
              data-testid="notify-email"
            />
          </label>
        )}
        <label className="notify-f">
          <span>{t("n.subject")}</span>
          <input
            type="text"
            value={title}
            maxLength={160}
            onChange={(e) => setTitle(e.target.value)}
            data-testid="notify-title"
          />
        </label>
        <label className="notify-f">
          <span>{t("n.message")}</span>
          <textarea
            rows={4}
            value={body}
            maxLength={5000}
            onChange={(e) => setBody(e.target.value)}
            data-testid="notify-body"
          />
        </label>
        <button type="button" className="btn primary" disabled={busy} onClick={send} data-testid="notify-send">
          {t("n.send")}
        </button>
      </section>
      <section className="card notify">
        <h2>{t("n.recent")}</h2>
        {recent.length === 0 ? (
          <div className="empty">{t("n.noneSent")}</div>
        ) : (
          <ul className="notify-list">
            {recent.map((r, i) => (
              <li key={i}>
                <b>{r.detail}</b>
                <small>{ago(r.at)}</small>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
