/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the profile page. It is replaced piece by piece with React components. */
import { cutSquare, dragFocus, frameStyle } from "./avatarCrop";
import { apiBase } from "./adsApi";

export function run(): void {
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const store = {
    get: (k) => {
      try {
        return localStorage.getItem(k);
      } catch (e) {
        return null;
      }
    },
    set: (k, v) => {
      try {
        localStorage.setItem(k, v);
      } catch (e) {}
    },
  };

  // theme: the same saved choice as the home page and the dashboard
  root.dataset.theme = (store.get("adbanao-theme") || store.get("theme")) === "dark" ? "dark" : "light";
  const themeBtn = $("themeBtn");
  const syncTheme = () => {
    themeBtn.dataset.mode = root.dataset.theme === "dark" ? "dark" : "light";
  };
  themeBtn.addEventListener("click", () => {
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    store.set("adbanao-theme", next);
    store.set("theme", next);
    syncTheme();
  });
  syncTheme();

  // account menu and the small-screen menu
  const btn = $("avatarBtn"),
    menu = $("avatarMenu");
  const closeMenu = () => {
    menu.hidden = true;
    btn.setAttribute("aria-expanded", "false");
  };
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    menu.hidden = !menu.hidden;
    btn.setAttribute("aria-expanded", String(!menu.hidden));
  });
  document.addEventListener("click", (e) => {
    if (!$("avatarWrap").contains(e.target)) closeMenu();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeMenu();
  });
  const menuBtn = $("menuBtn"),
    mobileNav = $("mobileNav");
  const setMenu = (open) => {
    mobileNav.hidden = !open;
    menuBtn.setAttribute("aria-expanded", String(open));
    $("menuIcon").innerHTML = open ? '<path d="M6 6l12 12M18 6L6 18"/>' : '<path d="M4 7h16M4 12h16M4 17h16"/>';
  };
  menuBtn.addEventListener("click", () => setMenu(mobileNav.hidden));
  mobileNav.addEventListener("click", (e) => {
    if (e.target.closest("a")) setMenu(false);
  });

  const show = (el, t, ok) => {
    el.textContent = t;
    el.className = "msg " + (ok ? "ok" : "err");
  };
  const busy = (b, on) => {
    b.disabled = on;
  };

  function fill(u) {
    $("who").textContent = "Signed in as " + u.email;
    const ch = (Array.from(u.display_name || u.email)[0] || "U").toUpperCase();
    btn.textContent = ch;
    $("bigInitial").textContent = ch;
    $("avName").textContent = u.display_name || u.email;
    $("avEmail").textContent = u.email;
    $("avatarWrap").classList.add("on");
    $("dashBtn").classList.add("on");
    if (u.role === "admin") {
      $("avAdmin").hidden = false;
      $("mobAdmin").hidden = false;
      $("roleChip").hidden = false;
    }
    setAvatar(u.has_avatar);
    [
      ["email", "email"],
      ["name", "display_name"],
      ["biz", "business_name"],
      ["phone", "phone"],
      ["lang", "language"],
    ].forEach(([id, k]) => {
      $(id).value = u[k] || (k === "language" ? "en" : "");
    });
  }
  AdBanaoAuth.requireUser("/next/#signin")
    .then(fill)
    .catch(() => {
      $("who").textContent = "Could not load your profile.";
    });

  $("profileForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const msg = $("profile-msg"),
      b = $("saveBtn");
    if (!$("name").value.trim()) {
      show(msg, "Name is required.", false);
      return;
    }
    busy(b, true);
    AdBanaoAuth.updateProfile({
      display_name: $("name").value,
      business_name: $("biz").value.trim() || null,
      phone: $("phone").value.trim() || null,
      language: $("lang").value,
    })
      .then((u) => {
        fill(u);
        show(msg, "Saved.", true);
      })
      .catch((err) => show(msg, err.message, false))
      .finally(() => busy(b, false));
  });

  $("pwForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const msg = $("password-msg"),
      b = $("pwBtn");
    if ($("new").value.length < 8) {
      show(msg, "New password must be 8 or more characters.", false);
      return;
    }
    busy(b, true);
    AdBanaoAuth.changePassword($("cur").value, $("new").value)
      .then(() => {
        $("cur").value = "";
        $("new").value = "";
        show(msg, "Password changed. Other devices were signed out.", true);
      })
      .catch((err) => show(msg, err.message, false))
      .finally(() => busy(b, false));
  });

  const signOut = () =>
    AdBanaoAuth.logout()
      .catch(() => {})
      .finally(() => {
        window.location.href = "/next/#signin";
      });
  $("avOut").addEventListener("click", signOut);
  $("mobOut").addEventListener("click", signOut);

  // ---- profile photo: pick, drag and zoom inside a round frame, save to the account ----
  const API = apiBase();
  const avatarUrl = () => API + "/users/me/avatar?t=" + Date.now();
  function setAvatar(has) {
    const url = has ? avatarUrl() : "";
    $("bigAvatar").classList.toggle("hidden", !has);
    $("bigInitial").classList.toggle("hidden", !!has);
    if (has) $("bigAvatar").src = url;
    btn.style.backgroundImage = has ? 'url("' + url + '")' : "";
    btn.classList.toggle("has-photo", !!has);
    $("rmPhoto").hidden = !has;
  }
  const FRAME = 280;
  let crop = { zoom: 1, fx: 50, fy: 50 },
    imgEl = null,
    panning = null,
    objUrl = null;
  const paint = () => {
    if (!imgEl) return;
    const s = frameStyle(imgEl.naturalWidth, imgEl.naturalHeight, crop, FRAME);
    Object.assign($("cropImg").style, {
      width: s.width + "px",
      height: s.height + "px",
      left: s.left + "px",
      top: s.top + "px",
    });
  };
  const closeCrop = () => {
    $("cropBack").hidden = true;
    if (objUrl) URL.revokeObjectURL(objUrl);
    objUrl = null;
    imgEl = null;
    $("crop-msg").textContent = "";
  };
  $("photo").addEventListener("change", (e) => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    if (!f.type.startsWith("image/")) {
      show($("photo-msg"), "Please choose an image.", false);
      return;
    }
    objUrl = URL.createObjectURL(f);
    const im = new Image();
    im.onload = () => {
      imgEl = im;
      crop = { zoom: 1, fx: 50, fy: 50 };
      $("cropZoom").value = "1";
      $("cropImg").src = objUrl;
      $("cropBack").hidden = false;
      paint();
      $("photo-msg").textContent = "";
    };
    im.onerror = () => {
      show($("photo-msg"), "That file could not be read as an image.", false);
      closeCrop();
    };
    im.src = objUrl;
  });
  $("cropZoom").addEventListener("input", (e) => {
    crop = { ...crop, zoom: +e.target.value };
    paint();
  });
  const fr = $("cropFrame");
  fr.addEventListener("pointerdown", (e) => {
    if (!imgEl) return;
    panning = { x: e.clientX, y: e.clientY, crop };
    fr.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  fr.addEventListener("pointermove", (e) => {
    if (!panning || !imgEl) return;
    crop = dragFocus(
      imgEl.naturalWidth,
      imgEl.naturalHeight,
      panning.crop,
      FRAME,
      e.clientX - panning.x,
      e.clientY - panning.y,
    );
    paint();
  });
  const endPan = () => {
    panning = null;
  };
  fr.addEventListener("pointerup", endPan);
  fr.addEventListener("pointercancel", endPan);
  $("cropCancel").addEventListener("click", closeCrop);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("cropBack").hidden) closeCrop();
  });
  $("cropSave").addEventListener("click", async () => {
    if (!imgEl) return;
    const b = $("cropSave"),
      msg = $("crop-msg");
    busy(b, true);
    msg.textContent = "";
    try {
      const blob = await cutSquare(imgEl, crop);
      const form = new FormData();
      form.append("file", blob, "profile.jpg");
      const res = await fetch(API + "/users/me/avatar", { method: "POST", body: form, credentials: "include" });
      if (!res.ok) {
        let t = "Could not save the photo.";
        try {
          const j = await res.json();
          t = (typeof j.detail === "string" ? j.detail : j.detail && j.detail.message) || t;
        } catch (x) {}
        throw new Error(t);
      }
      closeCrop();
      setAvatar(true);
      show($("photo-msg"), "Photo saved.", true);
    } catch (err) {
      show(msg, err.message || "Could not save the photo.", false);
    } finally {
      busy(b, false);
    }
  });
  $("rmPhoto").addEventListener("click", async () => {
    try {
      const res = await fetch(API + "/users/me/avatar", { method: "DELETE", credentials: "include" });
      if (!res.ok) throw new Error("Could not remove the photo.");
      setAvatar(false);
      show($("photo-msg"), "Photo removed.", true);
    } catch (err) {
      show($("photo-msg"), err.message, false);
    }
  });
}
