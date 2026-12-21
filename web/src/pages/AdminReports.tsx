import { useCallback, useEffect, useState } from "react";

type Tr = (key: string, vars?: Record<string, string>) => string;
type Api = <T>(method: string, path: string, body?: unknown) => Promise<T>;

interface Report {
  id: number;
  email: string | null;
  display_name: string | null;
  message: string;
  page: string;
  status: string;
  reply: string | null;
  created_at: string;
}

/** The admin's Reports page: problems people reported from the ad maker, with a box to answer and close each one. */
export function AdminReports({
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
  const [status, setStatus] = useState<"open" | "resolved" | "all">("open");
  const [items, setItems] = useState<Report[]>([]);
  const [open, setOpen] = useState(0);
  const [replies, setReplies] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(0);

  const load = useCallback(() => {
    api<{ open: number; items: Report[] }>("GET", "/admin/reports?status=" + status)
      .then((d) => {
        setItems(Array.isArray(d.items) ? d.items : []);
        setOpen(Number(d.open) || 0);
      })
      .catch(() => toast(t("r.fail"), true));
    // `api`, `t` and `toast` are new functions on every render of the dashboard; look again when the page or the filter changes.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);

  useEffect(() => {
    if (active) load();
  }, [active, load]);

  const resolve = async (r: Report) => {
    setBusy(r.id);
    try {
      await api("POST", `/admin/reports/${r.id}/resolve`, { reply: (replies[r.id] ?? "").trim() });
      toast(t("r.done"));
      load();
    } catch {
      toast(t("r.fail"), true);
    } finally {
      setBusy(0);
    }
  };

  return (
    <div id="pageReports" hidden={!active} data-testid="reports-page">
      <section className="card reports">
        <div className="reports-head">
          <h2>{t("r.heading")}</h2>
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value as typeof status)}
            data-testid="reports-filter"
            aria-label={t("r.filter")}
          >
            <option value="open">{t("r.open", { n: String(open) })}</option>
            <option value="resolved">{t("r.resolved")}</option>
            <option value="all">{t("r.all")}</option>
          </select>
        </div>
        <p className="note">{t("r.help")}</p>
        {items.length === 0 ? (
          <div className="empty" data-testid="reports-empty">
            {t("r.none")}
          </div>
        ) : (
          <ul className="reports-list">
            {items.map((r) => (
              <li key={r.id} data-testid="report">
                <div className="reports-meta">
                  <b>{r.display_name ?? t("r.deleted")}</b>
                  <span>{r.email ?? ""}</span>
                  <small>{ago(r.created_at)}</small>
                </div>
                <p className="reports-msg">{r.message}</p>
                {r.status === "resolved" ? (
                  <p className="reports-reply">
                    <b>{t("r.answered")}</b> {r.reply || t("r.noReply")}
                  </p>
                ) : (
                  <div className="reports-act">
                    <textarea
                      rows={2}
                      maxLength={1000}
                      placeholder={t("r.reply")}
                      value={replies[r.id] ?? ""}
                      onChange={(e) => setReplies({ ...replies, [r.id]: e.target.value })}
                    />
                    <button
                      type="button"
                      className="btn primary"
                      disabled={busy === r.id}
                      onClick={() => resolve(r)}
                      data-testid="report-resolve"
                    >
                      {t("r.resolve")}
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
