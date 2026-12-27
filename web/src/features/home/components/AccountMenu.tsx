import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { User } from "@/features/auth";
import { API_BASE } from "@/shared/api/client";

import styles from "./SiteHeader.module.css";

/** Props of {@link AccountMenu}. */
export interface AccountMenuProps {
  user: User;
  /** Changes when the photo may have changed, so the browser does not show an old one. */
  photoVersion: number;
  onSignOut: () => void;
}

/** The round button with the person's photo or first letter, and the links it opens. */
export function AccountMenu({ user, photoVersion, onSignOut }: AccountMenuProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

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

  const [initial = "?"] = user.display_name.trim() || user.email;
  return (
    <div ref={wrap} className={styles.account}>
      <button
        ref={button}
        type="button"
        className={styles.avatar}
        data-testid="avatar"
        aria-label={t("home.account", { email: user.email })}
        aria-expanded={open}
        aria-controls="home-account"
        onClick={() => {
          setOpen(!open);
        }}
      >
        {user.has_avatar ? (
          <img src={`${API_BASE}/users/me/avatar?t=${String(photoVersion)}`} alt="" />
        ) : (
          initial.toUpperCase()
        )}
      </button>
      <div id="home-account" className={styles.accountMenu} hidden={!open}>
        <p className={styles.who}>
          <strong data-testid="account-name">{user.display_name}</strong>
          <span>{user.email}</span>
        </p>
        <a href="/next/dashboard" data-testid="menu-dashboard">
          {t("dash")}
        </a>
        <a href="/next/create">{t("home.create")}</a>
        <a href="/next/profile">{t("home.profile")}</a>
        {user.role === "admin" ? <a href="/next/admin">{t("home.admin")}</a> : null}
        <button type="button" data-testid="sign-out" onClick={onSignOut}>
          {t("home.signOut")}
        </button>
      </div>
    </div>
  );
}
