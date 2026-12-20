import { useCallback, useEffect, useRef, useState } from "react";

import { apiBase } from "@/lib/auth";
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
  en: { title: "Notifications", all: "Mark all read", none: "No notifications yet.", aria: "Notifications", ago: ago },
  bn: { title: "নোটিফিকেশন", all: "সব পড়া হয়েছে", none: "এখনও কোনো নোটিফিকেশন নেই।", aria: "নোটিফিকেশন", ago: agoBn },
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

async function call<T>(method: string, path: string): Promise<T | null> {
  const res = await fetch(apiBase() + path, { method, credentials: "include" });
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
      if (e.key === "Escape") setOpen(false);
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
                <button type="button" className={n.read ? "nb-item" : "nb-item unread"} onClick={() => readOne(n)}>
                  <b>{n.title}</b>
                  {n.body && <span>{n.body}</span>}
                  <small>{w.ago(n.created_at)}</small>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
