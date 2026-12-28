import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type PointerEvent } from "react";
import { useTranslation } from "react-i18next";

import { AccountData } from "@/components/AccountData";
import { AppHeader, type HeaderUser } from "@/components/AppHeader";
import { serverMessage } from "@/shared/api/apiError";
import { go } from "@/shared/lib/nav";
import { forgetMe, knownUser, logout, me, type User } from "@/features/auth";
import { changePassword, updateProfile } from "@/features/profile";
import { API_BASE } from "@/shared/api/client";
import { useErrorText } from "@/shared/lib/useErrorText";
import { usePageChrome } from "@/legacy/usePageChrome";
import css from "@/legacy/pages/profile.css?raw";
import { cutSquare, dragFocus, frameStyle, type Crop } from "@/legacy/pages/avatarCrop";

const FONTS = [
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@500;600;700&display=swap",
];
const FRAME = 280;

interface Msg {
  text: string;
  cls: string;
}
const EMPTY: Msg = { text: "", cls: "msg" };
const say = (text: string, ok: boolean): Msg => ({ text, cls: "msg " + (ok ? "ok" : "err") });
/** Clearing a message keeps its colour class, as the old page did. */
const cleared = (m: Msg): Msg => ({ text: "", cls: m.cls });

function remember(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* no storage: the choice lasts until the page closes */
  }
}

function startingTheme(): "light" | "dark" {
  let saved: string | null = null;
  try {
    saved = localStorage.getItem("adbanao-theme") || localStorage.getItem("theme");
  } catch {
    /* no storage */
  }
  return saved === "dark" ? "dark" : "light";
}

function initialOf(u: User): string {
  return (Array.from(u.display_name || u.email)[0] || "U").toUpperCase();
}

export function Profile() {
  const { t } = useTranslation();
  const reason = useErrorText();
  usePageChrome({ title: t("profile.pageTitle"), css, fonts: FONTS });
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [user, setUser] = useState<User | null>(() => knownUser());
  const [failed, setFailed] = useState(false);
  const [avatarStamp, setAvatarStamp] = useState<number | null>(null);

  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [biz, setBiz] = useState("");
  const [phone, setPhone] = useState("");
  const [language, setLanguage] = useState("");
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [saving, setSaving] = useState(false);
  const [changing, setChanging] = useState(false);
  const [photoMsg, setPhotoMsg] = useState<Msg>(EMPTY);
  const [profileMsg, setProfileMsg] = useState<Msg>(EMPTY);
  const [passwordMsg, setPasswordMsg] = useState<Msg>(EMPTY);

  // the photo cropper
  const [cropOpen, setCropOpen] = useState(false);
  const [cropSrc, setCropSrc] = useState<string | null>(null);
  const [crop, setCrop] = useState<Crop>({ zoom: 1, fx: 50, fy: 50 });
  const [cropMsg, setCropMsg] = useState<Msg>(EMPTY);
  const [cropSaving, setCropSaving] = useState(false);
  const imgRef = useRef<HTMLImageElement | null>(null);
  const objUrl = useRef<string | null>(null);
  const panning = useRef<{ x: number; y: number; crop: Crop } | null>(null);
  const [natural, setNatural] = useState<{ w: number; h: number } | null>(null);

  useLayoutEffect(() => {
    setTheme(startingTheme());
  }, []);
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const fill = (u: User) => {
    setUser(u);
    setAvatarStamp(u.has_avatar ? Date.now() : null);
    setEmail(u.email || "");
    setName(u.display_name || "");
    setBiz(u.business_name || "");
    setPhone(u.phone || "");
    setLanguage(u.language || "en");
  };

  useEffect(() => {
    me()
      .then(fill)
      .catch(() => setFailed(true));
  }, []);

  const API = API_BASE;
  const avatarUrl = avatarStamp ? `${API}/users/me/avatar?t=${avatarStamp}` : null;
  const hasAvatar = !!avatarStamp;

  const headerUser: HeaderUser | null = user
    ? {
        initial: initialOf(user),
        name: user.display_name || user.email,
        email: user.email,
        isAdmin: user.role === "admin",
        avatarUrl,
      }
    : null;

  const switchTheme = () => {
    const nextTheme = theme === "dark" ? "light" : "dark";
    setTheme(nextTheme);
    remember("adbanao-theme", nextTheme);
    remember("theme", nextTheme);
  };
  const signOut = () => {
    logout()
      .catch(() => {})
      .finally(() => {
        go("/next/signin");
      });
  };

  const saveProfile = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setProfileMsg(say(t("profile.needName"), false));
      return;
    }
    setSaving(true);
    updateProfile({
      display_name: name,
      business_name: biz.trim() || null,
      phone: phone.trim() || null,
      language: language === "bn" ? "bn" : "en",
    })
      .then((u) => {
        fill(u);
        setProfileMsg(say(t("profile.saved"), true));
      })
      .catch((err: unknown) => setProfileMsg(say(reason(err), false)))
      .finally(() => setSaving(false));
  };

  const savePassword = (e: FormEvent) => {
    e.preventDefault();
    if (next.length < 8) {
      setPasswordMsg(say(t("profile.password.short"), false));
      return;
    }
    setChanging(true);
    changePassword(cur, next)
      .then(() => {
        setCur("");
        setNext("");
        setPasswordMsg(say(t("profile.password.saved"), true));
      })
      .catch((err: unknown) => setPasswordMsg(say(reason(err), false)))
      .finally(() => setChanging(false));
  };

  // ---- profile photo: pick, drag and zoom inside a round frame, save to the account ----
  const closeCrop = () => {
    setCropOpen(false);
    if (objUrl.current) URL.revokeObjectURL(objUrl.current);
    objUrl.current = null;
    imgRef.current = null;
    setNatural(null);
    setCropSrc(null);
    setCropMsg((m) => cleared(m));
  };

  const pickFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    if (!f.type.startsWith("image/")) {
      setPhotoMsg(say(t("profile.photo.notImage"), false));
      return;
    }
    const url = URL.createObjectURL(f);
    objUrl.current = url;
    const im = new Image();
    im.onload = () => {
      imgRef.current = im;
      setNatural({ w: im.naturalWidth, h: im.naturalHeight });
      setCrop({ zoom: 1, fx: 50, fy: 50 });
      setCropSrc(url);
      setCropOpen(true);
      setPhotoMsg((m) => cleared(m));
    };
    im.onerror = () => {
      setPhotoMsg(say(t("profile.photo.unreadable"), false));
      closeCrop();
    };
    im.src = url;
  };

  useEffect(() => {
    if (!cropOpen) return;
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeCrop();
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [cropOpen]);

  const imgStyle = natural
    ? (() => {
        const s = frameStyle(natural.w, natural.h, crop, FRAME);
        return { width: s.width + "px", height: s.height + "px", left: s.left + "px", top: s.top + "px" };
      })()
    : undefined;

  const down = (e: PointerEvent<HTMLDivElement>) => {
    if (!imgRef.current) return;
    panning.current = { x: e.clientX, y: e.clientY, crop };
    e.currentTarget.setPointerCapture(e.pointerId);
    e.preventDefault();
  };
  const move = (e: PointerEvent<HTMLDivElement>) => {
    const p = panning.current;
    const im = imgRef.current;
    if (!p || !im) return;
    setCrop(dragFocus(im.naturalWidth, im.naturalHeight, p.crop, FRAME, e.clientX - p.x, e.clientY - p.y));
  };
  const endPan = () => {
    panning.current = null;
  };

  const saveCrop = async () => {
    const im = imgRef.current;
    if (!im) return;
    setCropSaving(true);
    setCropMsg((m) => cleared(m));
    try {
      const blob = await cutSquare(im, crop);
      const form = new FormData();
      form.append("file", blob, "profile.jpg");
      const res = await fetch(API + "/users/me/avatar", { method: "POST", body: form, credentials: "include" });
      forgetMe();
      if (!res.ok) throw new Error(await serverMessage(res, t("profile.photo.saveFailed")));
      closeCrop();
      setAvatarStamp(Date.now());
      setPhotoMsg(say(t("profile.photo.saved"), true));
    } catch (err) {
      setCropMsg(say((err as Error).message || t("profile.photo.saveFailed"), false));
    } finally {
      setCropSaving(false);
    }
  };

  const removePhoto = async () => {
    try {
      const res = await fetch(API + "/users/me/avatar", { method: "DELETE", credentials: "include" });
      forgetMe();
      if (!res.ok) throw new Error(t("profile.photo.removeFailed"));
      setAvatarStamp(null);
      setPhotoMsg(say(t("profile.photo.removed"), true));
    } catch (err) {
      setPhotoMsg(say((err as Error).message, false));
    }
  };

  const initial = user ? initialOf(user) : "U";

  return (
    // The old pages sat in a wrapper like this one, and the site's own styles (#root > div > header) reach in through it.
    <div style={{ display: "contents" }}>
      <AppHeader
        current="profile"
        user={headerUser}
        onSignOut={signOut}
        onTheme={switchTheme}
        themeMode={theme}
        mobileCurrent={false}
      />

      <main className="wrap pf" id="pf">
        <section className="pf-hero">
          <div className="pf-av">
            <div className="pf-bigav">
              <img
                id="bigAvatar"
                className={hasAvatar ? undefined : "hidden"}
                alt={t("profile.photo")}
                src={avatarUrl ?? undefined}
              />
              <span id="bigInitial" className={hasAvatar ? "hidden" : undefined}>
                {initial}
              </span>
            </div>
            <label htmlFor="photo" className="pf-cam" title={t("profile.photo.change")}>
              <span className="sr-only">{t("profile.photo.change")}</span>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
                <circle cx="12" cy="13" r="3.5" />
              </svg>
            </label>
            <input
              id="photo"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="sr-only"
              onChange={pickFile}
            />
          </div>
          <div className="pf-title">
            <h1>{t("profile.title")}</h1>
            <p id="who">
              {failed
                ? t("profile.failed")
                : user
                  ? t("profile.signedInAs", { email: user.email })
                  : `${t("ui.loading")}…`}
            </p>
            <p>
              <button type="button" id="rmPhoto" className="btn-line sm" hidden={!hasAvatar} onClick={removePhoto}>
                {t("profile.photo.remove")}
              </button>{" "}
              <span id="photo-msg" role="status" className={photoMsg.cls}>
                {photoMsg.text}
              </span>
            </p>
            <div className="pf-chips">
              <span className="pf-chip">{t("profile.free")}</span>
              <span className="pf-chip alt" id="roleChip" hidden={user?.role !== "admin"}>
                {t("home.admin")}
              </span>
            </div>
          </div>
        </section>

        <div className="pf-cols">
          <section className="pf-card">
            <div className="pf-head">
              <span className="pf-ic" aria-hidden="true">
                ◉
              </span>
              <div>
                <h2>{t("profile.details")}</h2>
                <p>{t("profile.details.lede")}</p>
              </div>
            </div>
            <form id="profileForm" noValidate className="pf-grid" onSubmit={saveProfile}>
              <div className="span2">
                <label htmlFor="email">{t("auth.em")}</label>
                <input id="email" type="email" disabled value={email} readOnly />
              </div>
              <div>
                <label htmlFor="name">{t("admin.name")}</label>
                <input
                  id="name"
                  required
                  maxLength={100}
                  autoComplete="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="biz">
                  {t("profile.business")} <small>{t("editor.optional")}</small>
                </label>
                <input
                  id="biz"
                  maxLength={200}
                  autoComplete="organization"
                  value={biz}
                  onChange={(e) => setBiz(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="phone">
                  {t("admin.user.phone")} <small>{t("editor.optional")}</small>
                </label>
                <input
                  id="phone"
                  type="tel"
                  maxLength={30}
                  autoComplete="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="lang">{t("admin.language")}</label>
                <select id="lang" value={language} onChange={(e) => setLanguage(e.target.value)}>
                  <option value="en">English</option>
                  <option value="bn">বাংলা</option>
                </select>
              </div>
              <div className="span2 pf-actions">
                <button id="saveBtn" className="btn" disabled={saving}>
                  {t("profile.save")}
                </button>
                <p id="profile-msg" role="status" className={profileMsg.cls}>
                  {profileMsg.text}
                </p>
              </div>
            </form>
          </section>

          <section className="pf-card">
            <div className="pf-head">
              <span className="pf-ic" aria-hidden="true">
                🔒
              </span>
              <div>
                <h2>{t("profile.password")}</h2>
                <p>{t("profile.password.lede")}</p>
              </div>
            </div>
            <form id="pwForm" noValidate className="pf-grid one" onSubmit={savePassword}>
              <div>
                <label htmlFor="cur">{t("profile.password.current")}</label>
                <input
                  id="cur"
                  type="password"
                  autoComplete="current-password"
                  value={cur}
                  onChange={(e) => setCur(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="new">
                  {t("pw.new")} <small>{t("profile.password.rule")}</small>
                </label>
                <input
                  id="new"
                  type="password"
                  minLength={8}
                  autoComplete="new-password"
                  value={next}
                  onChange={(e) => setNext(e.target.value)}
                />
              </div>
              <div className="pf-actions">
                <button id="pwBtn" className="btn-line" disabled={changing}>
                  {t("profile.password.save")}
                </button>
                <p id="password-msg" role="status" className={passwordMsg.cls}>
                  {passwordMsg.text}
                </p>
              </div>
            </form>
            <div className="pf-tips">
              <b>{t("profile.safe")}</b>
              <ul>
                <li>{t("profile.safe.1")}</li>
                <li>{t("profile.safe.2")}</li>
              </ul>
            </div>
          </section>

          <AccountData />
        </div>
      </main>

      <div id="cropBack" className="crop-back" hidden={!cropOpen}>
        <div className="crop" role="dialog" aria-modal="true" aria-labelledby="cropTitle">
          <h2 id="cropTitle">{t("profile.crop")}</h2>
          <p>{t("profile.crop.hint")}</p>
          <div
            id="cropFrame"
            className="crop-frame"
            onPointerDown={down}
            onPointerMove={move}
            onPointerUp={endPan}
            onPointerCancel={endPan}
          >
            <img id="cropImg" alt="" draggable={false} src={cropSrc ?? undefined} style={imgStyle} />
          </div>
          <label className="crop-zoom">
            {t("editor.photo.zoom")}{" "}
            <input
              id="cropZoom"
              type="range"
              min="1"
              max="3"
              step="0.02"
              value={crop.zoom}
              onChange={(e) => setCrop({ ...crop, zoom: +e.target.value })}
            />
          </label>
          <div className="crop-actions">
            <button type="button" id="cropCancel" className="btn-line" onClick={closeCrop}>
              {t("ui.cancel")}
            </button>
            <button type="button" id="cropSave" className="btn" disabled={cropSaving} onClick={() => void saveCrop()}>
              {t("profile.photo.save")}
            </button>
          </div>
          <p id="crop-msg" role="status" className={cropMsg.cls}>
            {cropMsg.text}
          </p>
        </div>
      </div>
    </div>
  );
}
