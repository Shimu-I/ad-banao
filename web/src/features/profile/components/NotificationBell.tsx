import { Bell, Flag, Megaphone, UserPlus } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { API_BASE, apiFetch } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import i18n, { type Lang } from "@/shared/i18n";
import { cn } from "@/shared/lib/utils";
import { Button, Dialog } from "@/shared/ui";
import { serverText } from "@/shared/i18n/serverWords";

type Notes = components["schemas"]["NotificationList"];
type Note = Notes["items"][number];

const PATH = `${API_BASE}/notifications`;
const MINUTE = 60;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/** How long ago a notice came, as the key of its words and the number in them. */
function ago(iso: string): [key: string, values: { n: number }] {
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < MINUTE) return ["bell.now", { n: 0 }];
  if (seconds < HOUR) return ["bell.minutes", { n: Math.floor(seconds / MINUTE) }];
  if (seconds < DAY) return ["bell.hours", { n: Math.floor(seconds / HOUR) }];
  return ["bell.days", { n: Math.floor(seconds / DAY) }];
}

/** A round icon for each kind of notice: a new sign-up, a reported problem, or an announcement. */
function KindIcon({ kind }: { kind: string }) {
  const Icon = kind === "signup" ? UserPlus : kind === "report" ? Flag : Megaphone;
  return (
    <span
      aria-hidden="true"
      className={cn(
        "flex size-9 shrink-0 items-center justify-center rounded-full bg-brand text-on-brand",
        kind === "report" && "bg-warning-bg text-warning-fg",
      )}
    >
      <Icon className="size-4.5" />
    </span>
  );
}

async function tell(path: string): Promise<void> {
  const answer = await apiFetch(PATH + path, { method: "POST" });
  if (!answer.ok) throw new Error(String(answer.status));
}

/** Props of {@link NotificationBell}. */
export interface NotificationBellProps {
  lang?: Lang;
  /** Milliseconds between two looks at the server. */
  poll?: number;
}

/**
 * The bell: shows the signed-in person's notifications from the server, with a count of the unread ones.
 * It looks again every minute and when it is opened. A failed request just leaves the last list in place.
 */
export function NotificationBell({ lang = "en", poll = 60_000 }: NotificationBellProps) {
  const t = i18n.getFixedT(lang);
  const [items, setItems] = useState<Note[]>([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const [shown, setShown] = useState<Note | null>(null);
  const count = unread > 99 ? "99+" : String(unread);
  const wrap = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  const load = useCallback(() => {
    apiFetch(PATH)
      .then(async (answer) => {
        if (!answer.ok) return;
        const notes = (await answer.json()) as Notes;
        setItems(notes.items);
        setUnread(notes.unread);
      })
      .catch(() => undefined); // offline: the last list stays
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, poll);
    return () => {
      clearInterval(timer);
    };
  }, [load, poll]);

  useEffect(() => {
    if (!open) return;
    const click = (event: MouseEvent) => {
      if (event.target instanceof Node && !wrap.current?.contains(event.target)) setOpen(false);
    };
    const key = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("click", click);
      document.removeEventListener("keydown", key);
    };
  }, [open]);

  const openOne = (note: Note) => {
    setShown(note);
    setOpen(false);
    if (note.read) return;
    setItems((list) => list.map((each) => (each.id === note.id ? { ...each, read: true } : each)));
    setUnread((before) => Math.max(0, before - 1));
    tell(`/${String(note.id)}/read`).catch(load);
  };
  const readAll = () => {
    setItems((list) => list.map((each) => ({ ...each, read: true })));
    setUnread(0);
    tell("/read-all").catch(load);
  };

  return (
    <div className="relative inline-flex font-sans" ref={wrap}>
      <Button
        ref={button}
        variant="ghost"
        size="icon"
        className="relative text-fg"
        data-testid="bell"
        aria-label={unread > 0 ? t("bell.unread", { n: count }) : t("bell.title")}
        aria-haspopup="true"
        aria-expanded={open}
        onClick={() => {
          if (!open) load();
          setOpen(!open);
        }}
      >
        <Bell aria-hidden="true" className="size-5" />
        {unread > 0 ? (
          <span
            className="absolute top-0.5 right-0 min-w-5 rounded-full bg-danger px-1 text-center text-xs/5 font-bold text-on-danger"
            data-testid="bell-count"
          >
            {count}
          </span>
        ) : null}
      </Button>
      <div
        className="absolute top-full -right-12 z-50 mt-2 w-[min(22rem,calc(100vw-2rem))] overflow-hidden rounded-card border border-line bg-surface text-fg shadow-raised"
        hidden={!open}
        role="dialog"
        aria-label={t("bell.title")}
        data-testid="bell-list"
      >
        <div className="flex items-center justify-between gap-2 border-b border-line py-1 pr-1 pl-4">
          <b>{t("bell.title")}</b>
          <Button variant="ghost" disabled={unread === 0} onClick={readAll}>
            {t("bell.readAll")}
          </Button>
        </div>
        {items.length === 0 ? (
          <p className="px-4 py-6 text-center text-fg-soft">{t("bell.none")}</p>
        ) : (
          <ul className="max-h-90 overflow-y-auto">
            {items.map((note) => (
              <li key={note.id} className="border-b border-line last:border-b-0">
                <button
                  type="button"
                  className={cn(
                    "flex w-full cursor-pointer items-start gap-3 px-4 py-3 text-left hover:bg-sunken",
                    "focus-visible:outline-3 focus-visible:-outline-offset-3 focus-visible:outline-focus",
                    !note.read && "bg-success-bg",
                  )}
                  onClick={() => {
                    openOne(note);
                  }}
                >
                  <KindIcon kind={note.kind} />
                  <span className="flex min-w-0 flex-1 flex-col">
                    <b className="wrap-anywhere">{serverText(note.title, note.title_words)}</b>
                    {note.body ? (
                      <span className="line-clamp-2 text-caption wrap-anywhere text-fg-soft">
                        {serverText(note.body, note.body_words)}
                      </span>
                    ) : null}
                    <small className="text-caption text-fg-soft">{t(...ago(note.created_at))}</small>
                  </span>
                  {note.read ? null : (
                    <i className="size-2.5 shrink-0 self-center rounded-full bg-outline" aria-hidden="true" />
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <Dialog
        open={shown !== null}
        onClose={() => {
          setShown(null);
        }}
        title={<span className="wrap-anywhere">{shown ? serverText(shown.title, shown.title_words) : null}</span>}
        description={shown ? t(...ago(shown.created_at)) : undefined}
        data-testid="note-full"
        footer={
          <Button
            data-testid="note-close"
            onClick={() => {
              setShown(null);
            }}
          >
            {t("ui.close")}
          </Button>
        }
      >
        {shown?.body ? (
          <p className="whitespace-pre-wrap wrap-anywhere">{serverText(shown.body, shown.body_words)}</p>
        ) : null}
      </Dialog>
    </div>
  );
}
