import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { API_BASE } from "@/shared/api/client";
import css from "./notificationBell.css?raw";

export interface Note {
  id: number;
  title: string;
  body: string;
  kind: string;
  created_at: string;
  read: boolean;
}

const WORDS = {
  en: {
    title: "Notifications",
    all: "Mark all read",
    none: "No notifications yet.",
    aria: "Notifications",
    close: "Close",
    ago: ago,
  },
  bn: {
    title: "নোটিফিকেশন",
    all: "সব পড়া হয়েছে",
    none: "এখনও কোনো নোটিফিকেশন নেই।",
    aria: "নোটিফিকেশন",
    close: "বন্ধ করুন",
    ago: agoBn,
  },
};

function ago(iso: string): string {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

function agoBn(iso: string): string {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  const n = (v: number) => v.toLocaleString("bn-BD");
  if (s < 60) return "এইমাত্র";
  if (s < 3600) return `${n(Math.floor(s / 60))} মিনিট আগে`;
  if (s < 86400) return `${n(Math.floor(s / 3600))} ঘণ্টা আগে`;
  return `${n(Math.floor(s / 86400))} দিন আগে`;
}

/** A round icon for each kind of notice: an announcement, a new sign-up, a reported problem. */
function KindIcon({ kind }: { kind: string }) {
  const path =
    kind === "signup" ? (
      <>
        <circle cx="10" cy="8" r="3.5" />
        <path d="M3.5 19.5c.6-3.6 3.2-5.5 6.5-5.5s5.9 1.9 6.5 5.5" />
        <path d="M19 8v6M16 11h6" />
      </>
    ) : kind === "report" ? (
      <>
        <path d="M6 21V4" />
        <path d="M6 5h11l-2 4 2 4H6" />
      </>
    ) : (
      <>
        <path d="M4 10v4h3l7 4V6L7 10z" />
        <path d="M17.5 9.5a4 4 0 0 1 0 5" />
      </>
    );
  return (
    <span className={`nb-ic nb-ic-${kind === "signup" || kind === "report" ? kind : "message"}`} aria-hidden="true">
      <svg viewBox="0 0 24 24">{path}</svg>
    </span>
  );
}

async function call<T>(method: string, path: string): Promise<T | null> {
  const res = await fetch(API_BASE + path, { method, credentials: "include" });
  if (!res.ok) throw new Error(String(res.status));
  return res.status === 204 ? null : ((await res.json()) as T);
}

/**
 * The bell: shows the signed-in person's notifications from the server, with a count of the unread ones.
 * It looks again every minute and when it is opened. A failed request just leaves the last list in place.
 */
export function NotificationBell({ lang = "en", poll = 60000 }: { lang?: "en" | "bn"; poll?: number }) {
  const w = WORDS[lang];
  const [items, setItems] = useState<Note[]>([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const [shown, setShown] = useState<Note | null>(null);
  const wrap = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    call<{ unread: number; items: Note[] }>("GET", "/notifications")
      .then((d) => {
        if (d && Array.isArray(d.items)) {
          setItems(d.items);
          setUnread(Number(d.unread) || 0);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const style = document.createElement("style");
    style.id = "nb-css";
    style.textContent = css;
    if (!document.getElementById("nb-css")) document.head.appendChild(style);
    load();
    const timer = window.setInterval(load, poll);
    return () => {
      window.clearInterval(timer);
      style.remove();
    };
  }, [load, poll]);

  useEffect(() => {
    const click = (e: MouseEvent) => {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        setShown(null);
      }
    };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("click", click);
      document.removeEventListener("keydown", key);
    };
  }, []);

  const readOne = (n: Note) => {
    if (n.read) return;
    setItems((list) => list.map((x) => (x.id === n.id ? { ...x, read: true } : x)));
    setUnread((c) => Math.max(0, c - 1));
    call("POST", `/notifications/${n.id}/read`).catch(load);
  };
  const openOne = (n: Note) => {
    readOne(n);
    setShown(n);
    setOpen(false);
  };
  const readAll = () => {
    setItems((list) => list.map((x) => ({ ...x, read: true })));
    setUnread(0);
    call("POST", "/notifications/read-all").catch(load);
  };

  return (
    <div className="nb" ref={wrap}>
      <button
        type="button"
        className="nb-btn"
        data-testid="bell"
        aria-label={w.aria}
        aria-haspopup="true"
        aria-expanded={open}
        onClick={(e) => {
          e.stopPropagation();
          if (!open) load();
          setOpen(!open);
        }}
      >
        <svg aria-hidden="true" viewBox="0 0 24 24">
          <path d="M6 9a6 6 0 0 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9z" />
          <path d="M10 20a2 2 0 0 0 4 0" />
        </svg>
        {unread > 0 && (
          <span className="nb-count" data-testid="bell-count">
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>
      <div className="nb-pop" hidden={!open} role="dialog" aria-label={w.title} data-testid="bell-list">
        <div className="nb-head">
          <b>{w.title}</b>
          <button type="button" className="nb-all" disabled={unread === 0} onClick={readAll}>
            {w.all}
          </button>
        </div>
        {items.length === 0 ? (
          <div className="nb-empty">{w.none}</div>
        ) : (
          <ul className="nb-list">
            {items.map((n) => (
              <li key={n.id}>
                <button type="button" className={n.read ? "nb-item" : "nb-item unread"} onClick={() => openOne(n)}>
                  <KindIcon kind={n.kind} />
                  <span className="nb-text">
                    <b>{n.title}</b>
                    {n.body && <span className="nb-prev">{n.body}</span>}
                    <small>{w.ago(n.created_at)}</small>
                  </span>
                  {!n.read && <i className="nb-dot" aria-hidden="true" />}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {shown &&
        createPortal(
          <div className="nb-back" role="presentation" onClick={() => setShown(null)}>
            <div
              className="nb-full"
              role="dialog"
              aria-modal="true"
              aria-label={shown.title}
              data-testid="note-full"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="nb-full-head">
                <KindIcon kind={shown.kind} />
                <div>
                  <h2>{shown.title}</h2>
                  <small>{w.ago(shown.created_at)}</small>
                </div>
              </div>
              {shown.body && <p className="nb-full-body">{shown.body}</p>}
              <div className="nb-full-actions">
                <button type="button" className="nb-close" data-testid="note-close" onClick={() => setShown(null)}>
                  {w.close}
                </button>
              </div>
            </div>
          </div>,
          document.body,
        )}
    </div>
  );
}
