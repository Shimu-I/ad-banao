import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Menu, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { NotificationBell } from "@/components/NotificationBell";
import { logout, meQuery } from "@/features/auth";
import { cn } from "@/shared/lib/utils";
import { buttonStyles, IconButton, LanguageSwitch, ThemeSwitch } from "@/shared/ui";

import { AccountMenu } from "./AccountMenu";
import styles from "./SiteHeader.module.css";

const SECTIONS = ["features", "how", "examples", "faq"];

const signOut = () => {
  void logout().catch(() => undefined); // offline: signed out on this device all the same
};

/** The top bar of the home page: its sections, the language and theme switches, and the way in or the account. */
export function SiteHeader() {
  const { t, i18n } = useTranslation();
  const { data: user, dataUpdatedAt } = useQuery(meQuery);
  const [open, setOpen] = useState(false);
  const bar = useRef<HTMLElement>(null);
  const close = () => {
    setOpen(false);
  };

  // A choice in the small-screen menu, a click beside it and Escape close it.
  useEffect(() => {
    if (!open) return;
    const click = (event: MouseEvent) => {
      if (event.target instanceof Element && (event.target.closest("a") || !bar.current?.contains(event.target)))
        setOpen(false);
    };
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("click", click);
      document.removeEventListener("keydown", key);
    };
  }, [open]);

  const sections = SECTIONS.map((id) => (
    <a key={id} href={`#${id}`}>
      {t(`nav.${id}`)}
    </a>
  ));

  return (
    <header ref={bar} className={styles.bar}>
      <div className={styles.row}>
        <a href="/next/" className={styles.brand} aria-label="AdBanao">
          <span className={styles.logo} aria-hidden="true">
            a.
          </span>
          <span className={cn(user && styles.wide)}>AdBanao</span>
        </a>
        <nav className={styles.sections} aria-label={t("home.sections")}>
          {sections}
        </nav>
        <div className={styles.tools}>
          <LanguageSwitch />
          <ThemeSwitch />
          {user ? (
            <>
              <a
                href="/next/dashboard"
                className={cn(buttonStyles({ variant: "secondary" }), styles.wide)}
                data-testid="dashboard-link"
              >
                {t("dash")}
              </a>
              <NotificationBell lang={i18n.language === "bn" ? "bn" : "en"} />
              <AccountMenu user={user} photoVersion={dataUpdatedAt} onSignOut={signOut} />
            </>
          ) : (
            <>
              <a href="/next/signin" className={cn(buttonStyles({ variant: "ghost" }), styles.wide)}>
                {t("signin")}
              </a>
              <a href="/next/signup" className={cn(buttonStyles(), styles.wide)}>
                {t("getStarted")}
                <ArrowRight aria-hidden="true" className="size-4" />
              </a>
            </>
          )}
          <IconButton
            className={styles.menuButton}
            label={t("aria.menu")}
            icon={open ? X : Menu}
            aria-expanded={open}
            aria-controls="home-menu"
            onClick={() => {
              setOpen(!open);
            }}
          />
        </div>
      </div>
      <nav id="home-menu" className={styles.menu} aria-label={t("home.menu")} hidden={!open}>
        {sections}
        {user ? (
          <>
            <a href="/next/dashboard">{t("dash")}</a>
            <a href="/next/profile">{t("home.profile")}</a>
            <button
              type="button"
              onClick={() => {
                close();
                signOut();
              }}
            >
              {t("home.signOut")}
            </button>
          </>
        ) : (
          <>
            <a href="/next/signin">{t("signin")}</a>
            <a href="/next/signup">{t("getStarted")}</a>
          </>
        )}
      </nav>
    </header>
  );
}
