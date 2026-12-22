import { useEffect, useRef, useState } from "react";

import { NotificationBell } from "./NotificationBell";

export interface HeaderUser {
  initial: string;
  name: string;
  email: string;
  isAdmin: boolean;
  avatarUrl: string | null;
  /** Spoken name of the round button, when it should say more than "Account menu". */
  accountLabel?: string;
  /** Hover text of the round button. */
  title?: string;
}

export interface HeaderLabels {
  features: string;
  how: string;
  examples: string;
  faq: string;
  dash: string;
  create: string;
  profile: string;
  admin: string;
  out: string;
  langAria: string;
  themeAria: string;
  menuAria: string;
}

export const ENGLISH_LABELS: HeaderLabels = {
  features: "Features",
  how: "How it works",
  examples: "Examples",
  faq: "FAQ",
  dash: "Dashboard",
  create: "Create ad",
  profile: "Profile",
  admin: "Admin",
  out: "Sign out",
  langAria: "Switch language",
  themeAria: "Switch between light and dark",
  menuAria: "Open menu",
};

export interface AppHeaderProps {
  current: "dashboard" | "create" | "profile";
  user: HeaderUser | null;
  onSignOut: () => void;
  onTheme: () => void;
  /** Set to put data-mode on the theme button (the profile page's styles read it). */
  themeMode?: "light" | "dark";
  labels?: HeaderLabels;
  /** The language switch (shown on the dashboard). */
  lang?: { current: "en" | "bn"; onSwitch: () => void };
  /** Whether the small-screen menu repeats the website links (the Create page's does not). */
  siteLinksInMenu?: boolean;
  /** Whether the small-screen menu marks the current page (the old profile page's did not). */
  mobileCurrent?: boolean;
  /** Letter shown on the round button before the person is known. */
  placeholder?: string;
}

const Sun = () => (
  <svg className="sun" aria-hidden="true" viewBox="0 0 24 24">
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  </svg>
);

/**
 * The top bar of the signed-in pages: website links, theme switch, Dashboard button, the round account button
 * with its menu, and the small-screen menu. The same markup the old pages had, so it looks the same.
 */
export function AppHeader({
  current,
  user,
  onSignOut,
  onTheme,
  themeMode,
  labels = ENGLISH_LABELS,
  lang,
  siteLinksInMenu = true,
  mobileCurrent = true,
  placeholder = "U",
}: AppHeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const click = (e: MouseEvent) => {
      if (!wrap.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("click", click);
      document.removeEventListener("keydown", key);
    };
  }, []);

  const cur = (page: AppHeaderProps["current"]) => (current === page ? ("page" as const) : undefined);
  const mcur = (page: AppHeaderProps["current"]) => (mobileCurrent ? cur(page) : undefined);
  const known = !!user;
  const avatarStyle = user?.avatarUrl ? { backgroundImage: `url("${user.avatarUrl}")` } : undefined;

  return (
    <header style={{ viewTransitionName: "app-header" }}>
      <div className="wrap">
        <div className="hdr">
          <a href="/next/" className="brand-link" aria-label="AdBanao">
            <span className="logo" aria-hidden="true">
              a.
            </span>
            <span className="wordmark">AdBanao</span>
          </a>
          <nav className="nav" aria-label="Main">
            <a href="/next/#features">{labels.features}</a>
            <a href="/next/#how">{labels.how}</a>
            <a href="/next/#examples">{labels.examples}</a>
            <a href="/next/#faq">{labels.faq}</a>
          </nav>
          <div className="hdr-right">
            {lang && (
              <button
                type="button"
                id="langBtn"
                data-testid="lang-toggle"
                className="pill"
                aria-label={labels.langAria}
                onClick={lang.onSwitch}
              >
                <span data-l="en" className={lang.current === "en" ? "on" : undefined}>
                  EN
                </span>{" "}
                /{" "}
                <span data-l="bn" className={lang.current === "bn" ? "on" : undefined}>
                  বাংলা
                </span>
              </button>
            )}
            {known && <NotificationBell lang={lang?.current ?? "en"} />}
            <button
              type="button"
              id="themeBtn"
              className="ic-btn theme-btn"
              aria-label={labels.themeAria}
              data-mode={themeMode}
              onClick={onTheme}
            >
              <Sun />
              <svg className="moon" aria-hidden="true" viewBox="0 0 24 24">
                <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
              </svg>
            </button>
            <a
              href="/next/dashboard"
              id="dashBtn"
              className={`btn-line sm dash-btn${current === "dashboard" ? " cur" : ""}${known ? " on" : ""}`}
              aria-current={cur("dashboard")}
            >
              {labels.dash}
            </a>
            <div className={known ? "avatar-wrap on" : "avatar-wrap"} id="avatarWrap" ref={wrap}>
              <button
                type="button"
                className={user?.avatarUrl ? "avatar has-photo" : "avatar"}
                id="avatarBtn"
                data-testid="avatar"
                aria-haspopup="true"
                aria-expanded={menuOpen}
                aria-label={user?.accountLabel ?? "Account menu"}
                title={user?.title}
                style={avatarStyle}
                onClick={(e) => {
                  e.stopPropagation();
                  setMenuOpen(!menuOpen);
                }}
              >
                {user ? user.initial : placeholder}
              </button>
              <div className="avatar-menu" id="avatarMenu" hidden={!menuOpen} role="menu">
                <div className="who">
                  <b id="avName" data-testid="account-name">
                    {user?.name}
                  </b>
                  <span id="avEmail">{user?.email}</span>
                </div>
                <a href="/next/dashboard" id="avDash" role="menuitem" aria-current={cur("dashboard")}>
                  {labels.dash}
                </a>
                <a href="/next/create" role="menuitem" aria-current={cur("create")}>
                  {labels.create}
                </a>
                <a href="/next/profile" role="menuitem" aria-current={cur("profile")}>
                  {labels.profile}
                </a>
                <a href="/next/admin" id="avAdmin" role="menuitem" hidden={!user?.isAdmin}>
                  {labels.admin}
                </a>
                <button type="button" id="avOut" data-testid="sign-out" role="menuitem" onClick={onSignOut}>
                  {labels.out}
                </button>
              </div>
            </div>
            <button
              type="button"
              id="menuBtn"
              className="ic-btn menu-btn"
              aria-expanded={mobileOpen}
              aria-controls="mobileNav"
              aria-label={labels.menuAria}
              onClick={() => setMobileOpen(!mobileOpen)}
            >
              <svg id="menuIcon" aria-hidden="true" viewBox="0 0 24 24">
                {mobileOpen ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
              </svg>
            </button>
          </div>
        </div>
        <div
          id="mobileNav"
          className="mobile-nav"
          hidden={!mobileOpen}
          onClick={(e) => {
            if ((e.target as HTMLElement).closest("a")) setMobileOpen(false);
          }}
        >
          {siteLinksInMenu && (
            <>
              <a href="/next/#features">{labels.features}</a>
              <a href="/next/#how">{labels.how}</a>
              <a href="/next/#examples">{labels.examples}</a>
              <a href="/next/#faq">{labels.faq}</a>
            </>
          )}
          <a href="/next/dashboard" className="no-sm" aria-current={mcur("dashboard")}>
            {labels.dash}
          </a>
          <a href="/next/create" aria-current={mcur("create")}>
            {labels.create}
          </a>
          <a href="/next/profile" aria-current={mcur("profile")}>
            {labels.profile}
          </a>
          <a href="/next/admin" id="mobAdmin" hidden={!user?.isAdmin}>
            {labels.admin}
          </a>
          <button type="button" id="mobOut" onClick={onSignOut}>
            {labels.out}
          </button>
        </div>
      </div>
    </header>
  );
}
