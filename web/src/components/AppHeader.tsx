import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { setLang } from "@/shared/i18n";

import { NotificationBell } from "./NotificationBell";

export interface HeaderUser {
  initial: string;
  name: string;
  email: string;
  isAdmin: boolean;
  avatarUrl: string | null;
}

/** The languages, each in its own words. */
const LANGUAGES = { en: "English", bn: "বাংলা" };

export interface AppHeaderProps {
  current: "dashboard" | "create" | "profile";
  user: HeaderUser | null;
  onSignOut: () => void;
  onTheme: () => void;
  /** Set to put data-mode on the theme button (the profile page's styles read it). */
  themeMode?: "light" | "dark";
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
  siteLinksInMenu = true,
  mobileCurrent = true,
  placeholder = "U",
}: AppHeaderProps) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language === "bn" ? "bn" : "en";
  const otherLang = lang === "bn" ? "en" : "bn";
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
          <a href="/next/" className="brand-link">
            <span className="logo" aria-hidden="true">
              a.
            </span>
            <span className="wordmark max-sm:sr-only">AdBanao</span>
          </a>
          <nav className="nav" aria-label={t("app.nav")}>
            <a href="/next/#features">{t("nav.features")}</a>
            <a href="/next/#how">{t("nav.how")}</a>
            <a href="/next/#examples">{t("nav.examples")}</a>
            <a href="/next/#faq">{t("nav.faq")}</a>
          </nav>
          <div className="hdr-right">
            <button
              type="button"
              data-testid="lang-toggle"
              className="pill"
              aria-label={t("aria.language", { name: LANGUAGES[otherLang] })}
              onClick={() => setLang(otherLang)}
            >
              <span lang={otherLang} className="on">
                {LANGUAGES[otherLang]}
              </span>
            </button>
            {known && <NotificationBell lang={lang} />}
            <button
              type="button"
              id="themeBtn"
              className="ic-btn theme-btn"
              aria-label={t("aria.theme")}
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
              {t("dash")}
            </a>
            <div className={known ? "avatar-wrap on" : "avatar-wrap"} id="avatarWrap" ref={wrap}>
              <button
                type="button"
                className={user?.avatarUrl ? "avatar has-photo" : "avatar"}
                id="avatarBtn"
                data-testid="avatar"
                aria-controls="avatarMenu"
                aria-expanded={menuOpen}
                aria-label={t("home.account", { email: user?.email ?? "" })}
                style={avatarStyle}
                onClick={(e) => {
                  e.stopPropagation();
                  setMenuOpen(!menuOpen);
                }}
              >
                {user ? user.initial : placeholder}
              </button>
              <div className="avatar-menu" id="avatarMenu" hidden={!menuOpen}>
                <div className="who">
                  <b id="avName" data-testid="account-name">
                    {user?.name}
                  </b>
                  <span id="avEmail">{user?.email}</span>
                </div>
                <a href="/next/dashboard" id="avDash" aria-current={cur("dashboard")}>
                  {t("dash")}
                </a>
                <a href="/next/create" aria-current={cur("create")}>
                  {t("home.create")}
                </a>
                <a href="/next/profile" aria-current={cur("profile")}>
                  {t("home.profile")}
                </a>
                <a href="/next/admin" id="avAdmin" hidden={!user?.isAdmin}>
                  {t("home.admin")}
                </a>
                <button type="button" id="avOut" data-testid="sign-out" onClick={onSignOut}>
                  {t("home.signOut")}
                </button>
              </div>
            </div>
            <button
              type="button"
              id="menuBtn"
              className="ic-btn menu-btn"
              aria-expanded={mobileOpen}
              aria-controls="mobileNav"
              aria-label={t("aria.menu")}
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
              <a href="/next/#features">{t("nav.features")}</a>
              <a href="/next/#how">{t("nav.how")}</a>
              <a href="/next/#examples">{t("nav.examples")}</a>
              <a href="/next/#faq">{t("nav.faq")}</a>
            </>
          )}
          <a href="/next/dashboard" className="no-sm" aria-current={mcur("dashboard")}>
            {t("dash")}
          </a>
          <a href="/next/create" aria-current={mcur("create")}>
            {t("home.create")}
          </a>
          <a href="/next/profile" aria-current={mcur("profile")}>
            {t("home.profile")}
          </a>
          <a href="/next/admin" id="mobAdmin" hidden={!user?.isAdmin}>
            {t("home.admin")}
          </a>
          <button type="button" id="mobOut" onClick={onSignOut}>
            {t("home.signOut")}
          </button>
        </div>
      </div>
    </header>
  );
}
