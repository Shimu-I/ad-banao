/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the old create.html page, copied unchanged. It is replaced piece by piece with React components. */
import { cutoutEnabled, cutoutSupported, removeBackground } from "./cutout";
import { approvalState, createAdsApi, errorText, errorWithRequestId, showNavAvatar } from "./adsApi";
import { prepareForUpload } from "./photoPrep";
import { showEmailGate, takeConfirmedNotice } from "./emailGate";
import { buildPost, PLATFORMS } from "./postText";
import bgGingko from "./backgrounds/gingko-autumn.jpg";
import bgTeal from "./backgrounds/teal-wash.jpg";
import bgTricolour from "./backgrounds/tricolour-brush.jpg";
import bgGreenYellow from "./backgrounds/green-yellow-wash.jpg";

export function run(): void {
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
  root.dataset.theme = (store.get("adbanao-theme") || store.get("theme")) === "dark" ? "dark" : "light";

  const $ = (id) => document.getElementById(id);
  const api = createAdsApi(); // the server: brand, product, photo and ad
  const esc = (s) =>
    String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

  /* ---------- header (same as the profile page) ---------- */
  const themeBtn = $("themeBtn");
  const syncTheme = () => {
    themeBtn.dataset.mode = root.dataset.theme === "dark" ? "dark" : "light";
  };
  themeBtn.addEventListener("click", () => {
    const n = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = n;
    store.set("adbanao-theme", n);
    store.set("theme", n);
    syncTheme();
  });
  syncTheme();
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

  /* ---------- sign-in guard: only signed-in users can open this page ---------- */
  AdBanaoAuth.requireUser("/next/#signin")
    .then((u) => {
      if (u.needs_email_verification)
        showEmailGate(u, {
          onDone: () => location.reload(),
          onSignOut: () =>
            AdBanaoAuth.logout()
              .catch(() => {})
              .finally(() => {
                location.href = "/next/#signin";
              }),
        }); // the server refuses new ads until the address is confirmed
      const ch = (Array.from(u.display_name || u.email)[0] || "U").toUpperCase();
      btn.textContent = ch;
      showNavAvatar(btn, u);
      $("avName").textContent = u.display_name || u.email;
      $("avEmail").textContent = u.email;
      $("avatarWrap").classList.add("on");
      $("dashBtn").classList.add("on");
      if (u.role === "admin") {
        $("avAdmin").hidden = false;
        $("mobAdmin").hidden = false;
      }
      if (takeConfirmedNotice()) toast("Email confirmed. You can create ads now.");
      if (!$("brand").value) $("brand").value = u.business_name || u.display_name || "";
      api
        .aiBackgrounds()
        .then((i) => {
          aiInfo = i;
          if (i.moods.length && !i.moods.some((m) => m.key === aiMood)) aiMood = i.moods[0].key;
          renderAiBg();
        })
        .catch(() => {}); // off unless the site owner set the Cloudflare keys
      api
        .listBrands()
        .then((bs) => {
          $("brandList").innerHTML = bs
            .filter((b) => !b.is_archived)
            .map((b) => `<option value="${esc(b.name)}">`)
            .join("");
        })
        .catch(() => {});
      const wanted = +new URLSearchParams(location.search).get("ad");
      if (wanted) void openDraft(wanted);
      window.__pageReady = true; // the guide script may load before or after this line runs
      if (window.AdBanaoGuide) AdBanaoGuide.maybeOpen();
    })
    .catch(() => {});
  const signOut = () =>
    AdBanaoAuth.logout()
      .catch(() => {})
      .finally(() => {
        window.location.href = "/next/#signin";
      });
  $("avOut").addEventListener("click", signOut);
  $("mobOut").addEventListener("click", signOut);

  /* ---------- mock data ---------- */
  const SZ = {
    fb: { w: 1200, h: 630, n: "Facebook post" },
    ig: { w: 1080, h: 1080, n: "Instagram square" },
    story: { w: 1080, h: 1920, n: "Instagram story" },
    banner: { w: 1200, h: 300, n: "Banner" },
  };
  const L = {
    fb: {
      photo: [0, 0, 44, 100],
      logo: [50, 8],
      headline: [50, 22, 46],
      tagline: [50, 55, 46],
      price: [50, 70],
      button: [74, 74],
    },
    ig: {
      photo: [0, 0, 100, 56],
      logo: [6, 4],
      headline: [6, 60, 88],
      tagline: [6, 75, 88],
      price: [6, 85],
      button: [62, 86],
    },
    story: {
      photo: [0, 0, 100, 50],
      logo: [8, 3],
      headline: [8, 54, 84],
      tagline: [8, 69, 84],
      price: [8, 80],
      button: [8, 90],
    },
    banner: {
      photo: [0, 0, 24, 100],
      logo: [27, 10],
      headline: [27, 28, 42],
      tagline: [27, 64, 42],
      price: [74, 18],
      button: [74, 60],
    },
  };
  const S = {
    fb: { logo: 2.4, headline: 4.2, tagline: 2.4, price: 3.4, button: 2.2 },
    ig: { logo: 3.4, headline: 6, tagline: 3.4, price: 5, button: 3.2 },
    story: { logo: 4, headline: 7.4, tagline: 4, price: 6, button: 4 },
    banner: { logo: 1.8, headline: 3, tagline: 1.8, price: 3, button: 1.8 },
  };
  const TPL = [
    { n: "Forest", bg: "#1d4a37", fg: "#f6f0e4", ac: "#8cc9a2" },
    { n: "Cream", bg: "#f6f0e4", fg: "#12221b", ac: "#1d4a37" },
    { n: "Sunrise", bg: "#f4c95d", fg: "#3b2300", ac: "#b4440e" },
    { n: "Midnight", bg: "#101f2e", fg: "#f3f6fa", ac: "#6fb7ff" },
    { n: "Sage", bg: "#dcebe0", fg: "#12221b", ac: "#2f6b4f" },
  ];
  const UNSUP = ["best in bangladesh", "বাংলাদেশের সেরা", "number 1", "#1", "cheapest"];
  const SHORT = { fb: "Facebook", ig: "Square", story: "Story", banner: "Banner" };
  const SYM = { BDT: "৳", USD: "$", EUR: "€", GBP: "£", INR: "₹" };
  const FIELDS = [
    ["desc", "Description", true],
    ["headline", "Headline"],
    ["tagline", "Tagline"],
    ["button", "Button text"],
  ];

  /* ---------- state ---------- */
  let lastSel = null,
    lang = "en",
    size = "fb",
    tpl = 0,
    sel = null,
    phase = "empty",
    hasPhoto = false,
    photoUrl = null,
    approved = false,
    aiLimit = false,
    ocrAck = false,
    demoName = "";
  let report = null,
    checking = false,
    approving = false; // the server's latest check of this ad; approval is the server's answer, never set here
  let adId = null,
    productId = null,
    copySource = "basic",
    saveTimer = null,
    saveSeq = 0,
    creating = false,
    productNote = false; // the saved draft
  /* backgrounds the user can choose; -1 means the plain colour of the chosen colour set. Nothing is picked for them. */
  const BGS = [
    { n: "Autumn leaves", k: "autumn-leaves", u: bgGingko },
    { n: "Teal wash", k: "teal-wash", u: bgTeal },
    { n: "Tricolour brush", k: "tricolour-brush", u: bgTricolour },
    { n: "Green and yellow", k: "green-yellow", u: bgGreenYellow },
  ];
  let bg = -1,
    panelOn = true,
    bgColor = null,
    bgAi = null,
    aiMood = "festive",
    aiInfo = { available: false, daily_limit: 5, moods: [] }; // bgAi: the key of a background an AI painted for this ad
  const hasBg = () => bg >= 0 || !!bgAi;
  const bgKey = () => bgAi || (bg < 0 ? null : BGS[bg].k);
  const bgUrl = () => (bgAi ? api.backgroundUrl(adId, bgAi.slice(-20)) : bg >= 0 ? BGS[bg].u : ""); // panelOn: the soft panel of the colour behind the words when a picture is the background
  let photoFile = null,
    cutKept = null,
    cutPend = null,
    cutBusy = false; // the original file is never changed; a cut-out is a separate picture
  let txt = {},
    els = {},
    hist = [],
    hi = -1,
    prog = null,
    progStep = 0,
    altIdx = {};
  let pan = null; // dragging the photo inside its frame
  let logoFile = null,
    logoUrl = null,
    brandId = null; // the brand's own logo; without one no logo is drawn
  let postPlat = "facebook",
    postTexts = {},
    postDirty = {},
    postInfo = { variations: "", delivery: "", order: "" };
  const feat = [],
    claims = []; // typed by the user; nothing is pre-filled

  const digits = (s) => (lang === "bn" ? String(s).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[d]) : String(s));
  const priceStr = () => SYM[$("cur").value] + digits($("price").value.trim());
  const isText = (k) => ["headline", "tagline", "button"].includes(k) || k.startsWith("ex_");
  const isExtra = (k) => k.startsWith("ex_");
  const PIECES = {
    photo: "Photo",
    logo: "Logo",
    headline: "Headline",
    tagline: "Tagline",
    price: "Price",
    button: "Button",
  };
  function initEls() {
    const l = L[size],
      s = S[size];
    els = { photo: { x: l.photo[0], y: l.photo[1], w: l.photo[2], h: l.photo[3] } };
    ["logo", "headline", "tagline", "price", "button"].forEach(
      (k) => (els[k] = { x: l[k][0], y: l[k][1], w: l[k][2] || null, fs: s[k] }),
    );
  }
  const photoSVG = (focus) =>
    photoUrl
      ? focus && (focus.fx != null || focus.fy != null || focus.zoom > 1)
        ? (() => {
            const z = focus.zoom || 1,
              fx = focus.fx ?? 50,
              fy = focus.fy ?? 50;
            return `<img src="${cutKept || photoUrl}" alt="Your product photo" draggable="false" style="position:absolute;width:${z * 100}%;height:${z * 100}%;left:${-(z - 1) * fx}%;top:${-(z - 1) * fy}%;object-fit:cover;object-position:${fx}% ${fy}%">`;
          })()
        : `<img src="${cutKept || photoUrl}" alt="Your product photo" draggable="false" style="width:100%;height:100%;object-fit:cover">`
      : `<svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" style="width:100%;height:100%" role="img" aria-label="Product photo placeholder"><rect width="100" height="100" fill="#e9dfc4"/><rect y="68" width="100" height="32" fill="#cdb98a"/><rect x="40" y="26" width="20" height="46" rx="6" fill="#c8841a"/><rect x="45" y="14" width="10" height="14" rx="2" fill="#8a5a10"/><rect x="42" y="42" width="16" height="18" rx="2" fill="#f6f0e4"/><ellipse cx="50" cy="74" rx="16" ry="3" fill="rgba(0,0,0,.15)"/></svg>`;

  /* ---------- history ---------- */
  const snap = () => JSON.stringify({ els, txt, size, tpl, bg, panelOn, bgColor, bgAi });
  const MAX_UNDO = 10; // at most 10 steps back, and so at most 10 forward
  function commit() {
    hist = hist.slice(0, hi + 1);
    hist.push(snap());
    while (hist.length > MAX_UNDO + 1) hist.shift();
    hi = hist.length - 1;
    renderTools();
  }
  function restore(i) {
    const s = JSON.parse(hist[i]);
    els = s.els;
    txt = s.txt;
    size = s.size;
    tpl = s.tpl;
    bg = s.bg ?? -1;
    panelOn = s.panelOn ?? true;
    bgColor = s.bgColor ?? null;
    bgAi = s.bgAi ?? null;
    hi = i;
    edited(true);
    renderAll();
  }
  $("undo").onclick = () => hi > 0 && restore(hi - 1);
  $("redo").onclick = () => hi < hist.length - 1 && restore(hi + 1);
  function renderTools() {
    $("undo").disabled = hi <= 0;
    $("redo").disabled = hi >= hist.length - 1;
  }

  /* ---------- canvas ---------- */
  let typingIn = false; // true while someone types straight into a piece: redrawing then would throw the cursor away
  function renderCanvas() {
    if (typingIn) return;
    const c = $("canvas"),
      s = SZ[size],
      t = TPL[tpl],
      r = s.w / s.h;
    c.style.setProperty("--ar", s.w + " / " + s.h);
    c.style.setProperty("--rr", r);
    c.style.setProperty("--cw", `max(16rem, calc((100svh / var(--z, 1) - 24rem) * ${r}))`);
    c.style.fontFamily = lang === "bn" ? "'Hind Siliguri'" : "'DM Sans'";
    if (phase === "empty") {
      c.innerHTML = `<div class="cv-empty"><div><b>Add a photo to start</b><span>Then press “Create my ad”.</span></div></div>`;
      return;
    }
    if (phase === "generating") {
      c.innerHTML = `<div class="cv-gen"><span>Making your ad…</span></div>`;
      return;
    }
    const p = els.photo,
      box = (k, inner, st = "") => {
        const e = els[k],
          on = sel === k,
          tx = isText(k);
        return `<div data-el="${k}" data-testid="piece-${k}" tabindex="0" role="button" aria-label="${k}${tx ? ", " + esc(txt[k]) : ""}. Arrow keys move it." style="left:${e.x}%;top:${e.y}%;width:${e.w ? e.w + "%" : "max-content"};font-size:${e.fs}cqw;${st}${on ? `outline:2px dashed ${t.ac};outline-offset:5px;` : ""}">${inner}${on ? `<i class="hd" data-c="tl" style="left:-7px;top:-7px;cursor:nwse-resize"></i><i class="hd" data-c="tr" style="right:-7px;top:-7px;cursor:nesw-resize"></i><i class="hd" data-c="bl" style="left:-7px;bottom:-7px;cursor:nesw-resize"></i><i class="hd" data-c="br" style="right:-7px;bottom:-7px;cursor:nwse-resize"></i>` : ""}</div>`;
      };
    const ed = (k, t) => `<span class="ed" data-ed="${k}">${t}</span>`;
    const col = (k) => els[k].color || t.fg,
      fnt = () => "";
    const vis = (k, f) => (els[k] && !els[k].hidden ? f() : ""),
      showPhoto = !p.hidden;
    // with a picture behind the ad, a soft panel of the colour keeps the words readable (same rule as the server renderer)
    const bgc = bgColor || t.bg,
      wide = p.w < 100,
      panel =
        !hasBg() || !panelOn
          ? ""
          : `<div style="position:absolute;left:${wide && showPhoto ? p.x + p.w : 0}%;top:${wide ? 0 : showPhoto ? p.y + p.h : 0}%;right:0;bottom:0;background:${bgc}e0"></div>`;
    c.innerHTML =
      `<div style="position:absolute;inset:0;background:${!hasBg() ? bgc : `url('${bgUrl()}') center/cover, ${bgc}`}"></div>${panel}
    ${showPhoto ? `<div data-photo="1" style="position:absolute;left:${p.x}%;top:${p.y}%;width:${p.w}%;height:${p.h}%;overflow:hidden;${sel === "photo" ? `outline:3px dashed ${t.ac};outline-offset:-3px;cursor:move;touch-action:none;` : ""}">${photoSVG(p)}${sel === "photo" ? ["tl", "tr", "bl", "br"].map((c) => `<i class="hd" data-pc="${c}" style="${c[1] === "l" ? "left" : "right"}:6px;${c[0] === "t" ? "top" : "bottom"}:6px;pointer-events:auto;cursor:${c === "tl" || c === "br" ? "nwse" : "nesw"}-resize;width:14px;height:14px"></i>`).join("") : ""}</div>` : ""}` +
      vis("logo", () =>
        !logoUrl
          ? ""
          : box(
              "logo",
              `<img src="${logoUrl}" alt="Logo" style="display:block;height:2.6em;max-width:30cqw;object-fit:contain">`,
            ),
      ) +
      vis("headline", () =>
        box(
          "headline",
          ed("headline", esc(txt.headline)),
          `color:${col("headline")};font-weight:700;line-height:1.15;`,
        ),
      ) +
      vis("tagline", () =>
        box("tagline", ed("tagline", esc(txt.tagline)), `color:${col("tagline")};line-height:1.3;`),
      ) +
      vis("price", () =>
        box(
          "price",
          `${$("orig").value.trim() ? `<s style="font-size:.6em;opacity:.75;margin-right:.4em">${SYM[$("cur").value]}${digits($("orig").value.trim())}</s>` : ""}${ed("price", priceStr())}<small style="font-size:.5em;margin-left:.4em;font-weight:500">${esc($("unit").value)}</small>`,
          `background:${els.price.fill || t.ac};color:${els.price.color || t.bg};padding:.3em .7em;border-radius:.5em;font-weight:700;`,
        ),
      ) +
      vis("button", () =>
        box(
          "button",
          ed("button", esc(txt.button)),
          `background:${els.button.fill || t.ac};color:${els.button.color || t.bg};padding:.5em 1.1em;border-radius:.6em;font-weight:700;`,
        ),
      ) +
      Object.keys(els)
        .filter((k) => isExtra(k) && !els[k].hidden)
        .map((k) => box(k, ed(k, esc(txt[k])), `color:${col(k)};font-weight:500;line-height:1.3;`))
        .join("");
    renderPanel();
    renderLayers();
  }
  function renderPanel() {
    const tp = $("tpanel"),
      ph = $("phPanel"),
      tx = sel && els[sel] && (isText(sel) || sel === "price"),
      pic = sel === "photo";
    if (sel && sel !== lastSel && phase === "done") {
      const se = $("secEdit");
      se.open = true;
      setTimeout(() => {
        try {
          se.scrollIntoView({ behavior: "smooth", block: "center" });
        } catch (e) {}
      }, 30);
    }
    lastSel = sel;
    tp.hidden = !tx || phase !== "done";
    ph.hidden = !pic || phase !== "done";
    $("noSel").hidden = !!sel && phase === "done";
    $("delSel").hidden = !sel || phase !== "done";
    $("delSel").textContent = !sel
      ? ""
      : isExtra(sel)
        ? "Delete this text"
        : "Delete " + (PIECES[sel] || "piece").toLowerCase();
    if (tx) {
      const e = els[sel],
        T = TPL[tpl],
        fillable = sel === "price" || sel === "button",
        isP = sel === "price";
      $("tpText").hidden = isP;
      $("tpTextL").hidden = isP;
      $("tpPriceNote").hidden = !isP;
      $("tpFillL").hidden = !fillable;
      if (document.activeElement !== $("tpText")) $("tpText").value = txt[sel] || "";
      $("tpSize").value = e.fs;
      $("tpColor").value = e.color || (fillable ? T.bg : T.fg);
      if (fillable) $("tpFill").value = e.fill || T.ac;
    }
    $("bgColor").value = bgColor || TPL[tpl].bg;
    $("bgColorClear").hidden = !bgColor;
    if (pic) {
      $("phW").value = els.photo.w;
      $("phH").value = els.photo.h;
      $("phZ").value = els.photo.zoom || 1;
      $("phX").value = els.photo.fx ?? 50;
      $("phY").value = els.photo.fy ?? 50;
    }
  }
  $("phZ").oninput = (e) => {
    els.photo.zoom = +e.target.value;
    edited();
    renderCanvas();
  };
  $("phZ").onchange = commit;
  $("phX").oninput = (e) => {
    els.photo.fx = +e.target.value;
    edited();
    renderCanvas();
  };
  $("phX").onchange = commit;
  $("phY").oninput = (e) => {
    els.photo.fy = +e.target.value;
    edited();
    renderCanvas();
  };
  $("phY").onchange = commit;
  $("phReset").onclick = () => {
    delete els.photo.fx;
    delete els.photo.fy;
    delete els.photo.zoom;
    edited();
    renderCanvas();
    renderPanel();
    commit();
  };
  $("phW").oninput = (e) => {
    els.photo.w = +e.target.value;
    edited();
    renderCanvas();
  };
  $("phW").onchange = commit;
  $("phH").oninput = (e) => {
    els.photo.h = +e.target.value;
    edited();
    renderCanvas();
  };
  $("phH").onchange = commit;
  $("phFill").onclick = () => {
    Object.assign(els.photo, { x: 0, y: 0, w: 100, h: 100 });
    edited();
    renderCanvas();
    commit();
  };
  /* The list of pieces: select, hide or bring back, delete. A deleted piece can be brought back from the list; extra text is removed for good. */
  function renderLayers() {
    const ul = $("layers");
    if (phase !== "done") {
      ul.innerHTML = "";
      return;
    }
    const keys = [...Object.keys(PIECES).filter((k) => k !== "logo" || logoUrl), ...Object.keys(els).filter(isExtra)];
    ul.innerHTML = keys
      .map((k) => {
        const e = els[k],
          label = PIECES[k] || "Text: " + (txt[k] || "").slice(0, 22);
        return `<li class="${sel === k ? "on" : ""}${e.hidden ? " off" : ""}"><button type="button" class="ly-name" data-pick="${k}">${esc(label)}</button>
      <button type="button" class="ly-btn" data-vis="${k}" aria-label="${e.hidden ? "Show" : "Hide"} ${esc(label)}" title="${e.hidden ? "Show" : "Hide"}">${e.hidden ? "Show" : "Hide"}</button>${isExtra(k) ? `<button type="button" class="ly-btn" data-del="${k}" aria-label="Delete ${esc(label)}" title="Delete">✕</button>` : ""}</li>`;
      })
      .join("");
  }
  $("layers").onclick = (e) => {
    const pick = e.target.closest("[data-pick]"),
      vis = e.target.closest("[data-vis]"),
      del = e.target.closest("[data-del]");
    if (pick) {
      sel = pick.dataset.pick;
      renderCanvas();
    } else if (vis) {
      const k = vis.dataset.vis;
      els[k].hidden = !els[k].hidden;
      if (els[k].hidden && sel === k) sel = null;
      edited();
      renderCanvas();
      commit();
    } else if (del) {
      removePiece(del.dataset.del);
    }
  };
  function removePiece(k) {
    if (!els[k]) return;
    if (isExtra(k)) {
      delete els[k];
      delete txt[k];
    } else els[k].hidden = true;
    if (sel === k) sel = null;
    edited();
    renderCanvas();
    commit();
  }
  $("delSel").onclick = () => sel && removePiece(sel);
  let extraN = 0;
  $("addText").onclick = () => {
    if (phase !== "done") {
      toast("Create your ad first.");
      return;
    }
    if (Object.keys(els).filter(isExtra).length >= 6) {
      toast("You can add up to 6 extra texts.");
      return;
    }
    const k = "ex_" + Date.now().toString(36) + extraN++;
    els[k] = { x: 10, y: 88, w: 40, fs: 2.6 };
    txt[k] = "Your text";
    sel = k;
    edited();
    renderCanvas();
    commit();
    $("tpText").focus();
    $("tpText").select();
  };
  $("tpText").oninput = (e) => {
    txt[sel] = e.target.value;
    edited();
    renderCanvas();
    syncFields();
  };
  $("tpText").onchange = commit;
  $("tpSize").oninput = (e) => {
    els[sel].fs = +e.target.value;
    edited();
    renderCanvas();
  };
  $("tpSize").onchange = commit;
  $("tpColor").oninput = (e) => {
    els[sel].color = e.target.value;
    edited();
    renderCanvas();
  };
  $("tpColor").onchange = commit;
  $("tpFill").oninput = (e) => {
    els[sel].fill = e.target.value;
    edited();
    renderCanvas();
  };
  $("tpFill").onchange = commit;
  $("tpClear").onclick = () => {
    delete els[sel].color;
    delete els[sel].fill;
    edited();
    renderCanvas();
    renderPanel();
    commit();
  };
  $("bgColor").oninput = (e) => {
    bgColor = e.target.value;
    edited();
    renderCanvas();
  };
  $("bgColor").onchange = commit;
  $("bgColorClear").onclick = () => {
    bgColor = null;
    edited();
    renderCanvas();
    renderPanel();
    commit();
  };

  /* drag, resize, select (mock only) */
  let drag = null;
  $("canvas").addEventListener("pointerdown", (e) => {
    if (phase !== "done") return;
    if (e.target.closest("[contenteditable]")) return;
    if (typingIn && document.activeElement && document.activeElement.blur) document.activeElement.blur();
    const pc = e.target.closest("[data-pc]");
    if (pc) {
      const r = $("canvas").getBoundingClientRect(),
        p = els.photo;
      drag = {
        k: "photo",
        pc: pc.dataset.pc,
        sx: e.clientX,
        sy: e.clientY,
        o: { x: p.x, y: p.y, w: p.w, h: p.h },
        r,
        moved: false,
      };
      $("canvas").setPointerCapture(e.pointerId);
      e.preventDefault();
      return;
    }
    const el = e.target.closest("[data-el]");
    if (!el) {
      const ph = e.target.closest("[data-photo]");
      if (ph && sel === "photo") {
        const im = ph.querySelector("img"),
          r = ph.getBoundingClientRect();
        if (im && im.naturalWidth) {
          const z = els.photo.zoom || 1,
            ratio = Math.max(r.width / im.naturalWidth, r.height / im.naturalHeight) * z;
          pan = {
            sx: e.clientX,
            sy: e.clientY,
            fx: els.photo.fx ?? 50,
            fy: els.photo.fy ?? 50,
            ex: im.naturalWidth * ratio - r.width,
            ey: im.naturalHeight * ratio - r.height,
            moved: false,
            im,
            z,
          };
          $("canvas").setPointerCapture(e.pointerId);
          e.preventDefault();
          return;
        }
      }
      sel = ph ? "photo" : null;
      renderCanvas();
      return;
    }
    const k = el.dataset.el,
      r = $("canvas").getBoundingClientRect();
    sel = k;
    const hc = e.target.closest("[data-c]"),
      er = el.getBoundingClientRect();
    drag = {
      k,
      c: hc ? hc.dataset.c : null,
      sx: e.clientX,
      sy: e.clientY,
      ox: els[k].x,
      oy: els[k].y,
      ow: els[k].w,
      ofs: els[k].fs,
      wpx: er.width,
      hpx: er.height,
      r,
      moved: false,
    };
    $("canvas").setPointerCapture(e.pointerId);
    renderCanvas();
    e.preventDefault();
  });
  $("canvas").addEventListener("pointermove", (e) => {
    if (pan) {
      const dx = e.clientX - pan.sx,
        dy = e.clientY - pan.sy;
      pan.moved = true;
      if (pan.ex > 1) els.photo.fx = Math.max(0, Math.min(100, pan.fx - (dx / pan.ex) * 100));
      if (pan.ey > 1) els.photo.fy = Math.max(0, Math.min(100, pan.fy - (dy / pan.ey) * 100));
      const fx = els.photo.fx ?? 50,
        fy = els.photo.fy ?? 50;
      Object.assign(pan.im.style, {
        position: "absolute",
        width: pan.z * 100 + "%",
        height: pan.z * 100 + "%",
        left: -(pan.z - 1) * fx + "%",
        top: -(pan.z - 1) * fy + "%",
        objectPosition: fx + "% " + fy + "%",
      });
      return;
    }
    if (!drag) return;
    const k = drag.k,
      dx = ((e.clientX - drag.sx) / drag.r.width) * 100,
      dy = ((e.clientY - drag.sy) / drag.r.height) * 100;
    drag.moved = true;
    if (drag.pc) {
      const o = drag.o,
        c = drag.pc,
        M = 8;
      let { x, y, w, h } = o;
      if (c[1] === "r") w = Math.max(M, Math.min(100 - o.x, o.w + dx));
      else {
        const nx = Math.max(0, Math.min(o.x + o.w - M, o.x + dx));
        w = o.w - (nx - o.x);
        x = nx;
      }
      if (c[0] === "b") h = Math.max(M, Math.min(100 - o.y, o.h + dy));
      else {
        const ny = Math.max(0, Math.min(o.y + o.h - M, o.y + dy));
        h = o.h - (ny - o.y);
        y = ny;
      }
      Object.assign(els.photo, { x, y, w, h });
      const n = $("canvas").querySelector("[data-photo]");
      Object.assign(n.style, { left: x + "%", top: y + "%", width: w + "%", height: h + "%" });
      return;
    }
    if (drag.c) {
      const sgn = drag.c[1] === "r" ? 1 : -1,
        nw = Math.max(24, drag.wpx + sgn * (e.clientX - drag.sx)),
        f = nw / drag.wpx,
        E = els[k];
      E.fs = Math.max(1, Math.min(12, drag.ofs * f));
      if (drag.ow) E.w = Math.max(5, Math.min(100, drag.ow * f));
      const grow = ((nw - drag.wpx) / drag.r.width) * 100,
        growY = ((drag.hpx * f - drag.hpx) / drag.r.height) * 100;
      E.x = drag.c[1] === "l" ? Math.max(0, drag.ox - grow) : drag.ox;
      E.y = drag.c[0] === "t" ? Math.max(0, drag.oy - growY) : drag.oy;
      const n = $("canvas").querySelector(`[data-el="${k}"]`);
      n.style.left = E.x + "%";
      n.style.top = E.y + "%";
      n.style.fontSize = E.fs + "cqw";
      if (E.w) n.style.width = E.w + "%";
      return;
    }
    els[k].x = Math.max(0, Math.min(95, drag.ox + dx));
    els[k].y = Math.max(0, Math.min(95, drag.oy + dy));
    const n = $("canvas").querySelector(`[data-el="${k}"]`);
    n.style.left = els[k].x + "%";
    n.style.top = els[k].y + "%";
    if (els[k].w) n.style.width = els[k].w + "%";
  });
  $("canvas").addEventListener("pointerup", () => {
    if (pan) {
      const m = pan.moved;
      pan = null;
      if (m) {
        edited();
        renderPanel();
        commit();
      }
      return;
    }
    if (drag && drag.moved) {
      edited();
      renderPanel();
      commit();
    } else if (drag && !drag.c && !drag.pc && drag.k !== "photo" && els[drag.k]) {
      const now = Date.now();
      if (lastTap && lastTap.k === drag.k && now - lastTap.t < 450) {
        lastTap = null;
        const k = drag.k;
        drag = null;
        setTimeout(() => startEdit(k), 0);
        return;
      }
      lastTap = { k: drag.k, t: now };
    }
    drag = null;
  });
  $("canvas").addEventListener("pointercancel", () => {
    pan = null;
    drag = null;
  });
  $("canvas").addEventListener("keydown", (e) => {
    if (e.target.closest("[contenteditable]")) return;
    const el = e.target.closest("[data-el]");
    if (!el) return;
    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      removePiece(el.dataset.el);
      return;
    }
    const k = el.dataset.el,
      st = e.shiftKey ? 5 : 1,
      m = { ArrowLeft: [-st, 0], ArrowRight: [st, 0], ArrowUp: [0, -st], ArrowDown: [0, st] }[e.key];
    if (m) {
      e.preventDefault();
      sel = k;
      els[k].x = Math.max(0, Math.min(95, els[k].x + m[0]));
      els[k].y = Math.max(0, Math.min(95, els[k].y + m[1]));
      edited();
      renderCanvas();
      $("canvas").querySelector(`[data-el="${k}"]`).focus();
      commit();
    } else if ((e.key === "Enter" || e.key === " ") && sel !== k) {
      sel = k;
      renderCanvas();
      $("canvas").querySelector(`[data-el="${k}"]`).focus();
    }
  });

  /* double-click a piece to type straight into it, like Canva */
  function startEdit(k) {
    if (phase !== "done") return;
    sel = k;
    renderCanvas();
    const sp = $("canvas").querySelector(`[data-ed="${k}"]`);
    if (!sp) return;
    typingIn = true;
    const before = k === "price" ? $("price").value : txt[k];
    sp.contentEditable = "plaintext-only";
    if (sp.contentEditable !== "plaintext-only") sp.contentEditable = "true";
    sp.style.cursor = "text";
    sp.style.outline = "none";
    sp.parentNode.style.userSelect = "text";
    sp.focus();
    const rg = document.createRange();
    rg.selectNodeContents(sp);
    const sl = getSelection();
    sl.removeAllRanges();
    sl.addRange(rg);
    let done = false;
    const finish = (keep) => {
      if (done) return;
      done = true;
      typingIn = false;
      if (!keep) {
        if (k === "price") $("price").value = before;
        else txt[k] = before;
      }
      sp.contentEditable = "false";
      renderCanvas();
      syncFields();
      if (keep) {
        edited();
        commit();
      }
    };
    sp.addEventListener("input", () => {
      if (k === "price") {
        $("price").value = sp.textContent.replace(/[০-৯]/g, (d) => "০১২৩৪৫৬৭৮৯".indexOf(d)).replace(/[^0-9.,]/g, "");
        $("price").dispatchEvent(new Event("input", { bubbles: true }));
      } else {
        txt[k] = sp.textContent;
        syncFields();
      }
      edited(true);
    });
    sp.addEventListener("keydown", (ev) => {
      ev.stopPropagation();
      if (ev.key === "Enter") {
        ev.preventDefault();
        finish(true);
      } else if (ev.key === "Escape") {
        ev.preventDefault();
        finish(false);
      }
    });
    sp.addEventListener("blur", () => finish(true));
  }
  // the page redraws the ad on every press, so the browser never sends a double-click: spot two quick taps ourselves
  let lastTap = null;

  /* templates and sizes */
  function renderPickers() {
    $("tpls").innerHTML = TPL.map(
      (t, i) =>
        `<button type="button" data-t="${i}" data-testid="template-${i}" aria-pressed="${i === tpl}" aria-label="${t.n} colors" title="${t.n}" style="background:${t.bg}"><b style="background:${t.ac}"></b></button>`,
    ).join("");
    $("sizes").innerHTML = Object.entries(SZ)
      .map(
        ([k, s]) =>
          `<button type="button" class="chip-btn" data-s="${k}" aria-pressed="${k === size}" title="${s.w}×${s.h}">${SHORT[k]}</button>`,
      )
      .join("");
  }
  function renderAiBg() {
    const box = $("aiBg");
    if (!box) return;
    box.hidden = !aiInfo.available || phase !== "done";
    $("aiMoods").innerHTML = aiInfo.moods
      .map(
        (m) =>
          `<button type="button" class="chip-btn" data-mood="${m.key}" aria-pressed="${m.key === aiMood}">${esc(m.label)}</button>`,
      )
      .join("");
  }
  $("aiMoods").onclick = (e) => {
    const b = e.target.closest("[data-mood]");
    if (!b) return;
    aiMood = b.dataset.mood;
    renderAiBg();
  };
  $("aiBgGo").onclick = async () => {
    if (!adId || phase !== "done") return;
    const b = $("aiBgGo"),
      label = b.textContent;
    b.disabled = true;
    b.textContent = "Painting… this can take a few seconds";
    try {
      if (saveTimer) await saveNow();
      const ad = await api.makeAiBackground(adId, aiMood);
      bgAi = ad.background;
      bg = -1;
      edited(true);
      setSavedPic(ad);
      renderAll();
      commit();
      toast("New background made by AI.");
    } catch (err) {
      toast(errorText(err));
    } finally {
      b.disabled = false;
      b.textContent = label;
    }
  };
  function renderBgs() {
    $("bgs").innerHTML =
      `<button type="button" class="bg-opt" data-b="-1" aria-pressed="${bg < 0 && !bgAi}" title="Plain colour"><span class="bg-sw" style="background:${TPL[tpl].bg}"></span>Colour</button>` +
      BGS.map(
        (b, i) =>
          `<button type="button" class="bg-opt" data-b="${i}" aria-pressed="${i === bg}" title="${b.n}"><span class="bg-sw" style="background:url('${b.u}') center/cover"></span>${b.n}</button>`,
      ).join("");
  }
  $("panelTog").onchange = (e) => {
    panelOn = e.target.checked;
    edited();
    renderCanvas();
    commit();
  };
  $("bgs").onclick = (e) => {
    const b = e.target.closest("[data-b]");
    if (!b || phase === "empty" || phase === "generating") return;
    const n = +b.dataset.b;
    if (n === bg && !bgAi) return;
    bg = n;
    bgAi = null;
    edited();
    renderBgs();
    renderCanvas();
    commit();
  };
  $("tpls").onclick = (e) => {
    const b = e.target.closest("[data-t]");
    if (!b) return;
    tpl = +b.dataset.t;
    renderBgs();
    Object.values(els).forEach((x) => delete x.color);
    edited();
    renderPickers();
    renderCanvas();
    commit();
  };
  $("sizes").onclick = (e) => {
    const b = e.target.closest("[data-s]");
    if (!b) return;
    size = b.dataset.s;
    initEls();
    sel = null;
    edited();
    renderPickers();
    renderCanvas();
    commit();
  };

  /* ---------- checks ---------- */
  const findClaim = () => {
    const all = (txt.headline + " " + txt.tagline + " " + txt.desc).toLowerCase(),
      ok = claims.map((c) => c.toLowerCase());
    return UNSUP.find((u) => all.includes(u) && !ok.includes(u));
  };
  function stripClaims() {
    const re = new RegExp(
      "(" + UNSUP.map((u) => u.replace(/[.*+?^${}()|[\]\\#]/g, "\\$&")).join("|") + ")[:,.]?\\s*",
      "gi",
    );
    ["headline", "tagline", "desc"].forEach((k) => {
      const v = txt[k].replace(re, "").trim();
      txt[k] = v.charAt(0).toUpperCase() + v.slice(1);
    });
  }
  function computeChecks() {
    const bad = findClaim(),
      later = "Not checked yet. This check is built in a later step.";
    return [
      bad
        ? {
            id: "claim",
            s: "attn",
            t: "Risky claim found",
            r: `“${bad.replace(/^./, (c) => c.toUpperCase())}” is not in your allowed claims. Remove it or add it as an allowed claim.`,
            fix: true,
          }
        : {
            id: "claim",
            s: "pass",
            t: "Risky phrases",
            r: "No phrases like “best in Bangladesh”, “number 1” or “cheapest” were found.",
          },
      { id: "price", s: "unk", t: "Price matches", r: later },
      { id: "spell", s: "unk", t: "Text spelling", r: later },
      { id: "brand", s: "unk", t: "Brand colors and logo", r: later },
      { id: "photo", s: "unk", t: "Photo unchanged", r: later },
      { id: "ocr", s: "unk", t: "Text in the picture", r: later },
    ];
  }
  const approval = () =>
    approvalState({ phase, adId, report, approved, busy: !!saveTimer || checking || approving || exporting });
  const CHECK_NAMES = { price: "Price", claims: "Claims", brand: "Brand", integrity: "Photo unchanged" };
  const RESULT_NAMES = { verified: "passed", issue_found: "problem found", cannot_verify: "could not be checked" };
  /* Ask the server to check the saved ad. A reply that arrives after a newer edit is shown as out of date. */
  async function runChecks() {
    if (!adId || phase !== "done") return;
    const id = adId;
    checking = true;
    renderStatus();
    renderApprove();
    try {
      const r = await api.verifyAd(id);
      if (id !== adId) return;
      report = saveTimer ? { ...r, current: false } : r;
    } catch (e) {
      if (id === adId) toast("Could not check the ad: " + errorWithRequestId(e));
    } finally {
      checking = false;
      renderStatus();
      renderApprove();
      renderStepper();
    }
  }
  /* The status card shows only what needs the person: nothing when all is well. */
  const OKI = '<svg viewBox="0 0 24 24"><path d="M5 12l4 4 10-10"/></svg>',
    WARNI = '<svg viewBox="0 0 24 24"><path d="M12 5v8M12 17v.5"/></svg>',
    IDLEI = '<svg viewBox="0 0 24 24"><path d="M12 6v6l3 2"/></svg>';
  const AI_NAMES = { groq: "Groq", gemini: "Gemini", fake: "test stand-in, AI_FAKE" };
  function renderAiNote() {
    const n = $("aiNote");
    if (phase !== "done") {
      n.textContent = "";
      n.className = "ai-note";
      return;
    }
    const ai = AI_NAMES[copySource];
    n.className = "ai-note " + (ai ? "on" : "off");
    n.textContent = ai
      ? `✨ The words were written by AI (${ai}).`
      : copySource === "mixed"
        ? "✨ Partly written by AI, partly by you."
        : copySource === "you"
          ? "The words were edited by you."
          : "AI did not answer, so this is plain text. Press Rewrite to try again.";
  }
  function renderStatus() {
    renderAiNote();
    const m = $("statusMain");
    if (phase !== "done") {
      m.innerHTML = `<div class="st-head"><span class="st-dot idle">${IDLEI}</span>${phase === "generating" ? "Making your ad…" : "Your ad will appear here"}</div>`;
      return;
    }
    const issues = computeChecks().filter((c) => c.s === "attn"); // a risky claim can be removed here before the server checks again
    const fixes = issues
      .map(
        (c) =>
          `<div class="st-issue"><span><b>${c.t}.</b> ${c.r}</span>${c.fix ? '<button type="button" class="btn-line" data-fix>Fix it</button>' : ""}</div>`,
      )
      .join("");
    if (!report) {
      m.innerHTML =
        `<div class="st-head"><span class="st-dot idle">${IDLEI}</span>${checking ? "Checking your ad…" : "Draft saved."}</div>` +
        fixes;
      return;
    }
    const ok = report.result === "verified",
      title =
        {
          verified: "All checks passed",
          issue_found: "Problems found",
          cannot_verify: "Some checks could not be done",
        }[report.result] || "Checked";
    m.innerHTML =
      `<div class="st-head" data-testid="check-result" data-result="${esc(report.result)}"><span class="st-dot ${ok ? "ok" : "warn"}">${ok ? OKI : WARNI}</span>${title}${report.current ? "" : " (before your last change)"}</div>` +
      fixes +
      `<ul class="st-checks" data-testid="checks">` +
      report.checks
        .map(
          (c) =>
            `<li class="st-check ${c.result === "verified" ? "ok" : "warn"}" data-check="${esc(c.module)}" data-result="${esc(c.result)}"><b>${esc(CHECK_NAMES[c.module] || c.module)}: ${esc(RESULT_NAMES[c.result] || c.result)}.</b> ${esc(c.message)}${c.suggestion ? ` <span class="st-sug">${esc(c.suggestion)}</span>` : ""}</li>`,
        )
        .join("") +
      `</ul>`;
  }
  $("status").onclick = (e) => {
    if (e.target.closest("[data-fix]")) {
      stripClaims();
      edited();
      renderAll();
      commit();
      toast("Claim removed.");
    } // TODO(P4-12): POST /ads/{id}/checks/claim/fix
    if (e.target.closest("[data-ack]")) {
      ocrAck = true;
      edited(true);
      renderStatus();
      renderApprove();
    }
  };

  /* ---------- text results ---------- */
  $("texts").innerHTML = FIELDS.map(
    ([k, l, area]) => `<div><div class="tx-head"><label for="f_${k}">${l}</label><span data-badge class="badge"></span>
  <button type="button" class="btn-line" data-regen="${k}" aria-label="Regenerate ${l}">Rewrite</button></div>
  ${area ? `<textarea id="f_${k}" data-testid="field-${k}" rows="3" class="inp"></textarea>` : `<input id="f_${k}" data-testid="field-${k}" class="inp">`}</div>`,
  ).join("");
  FIELDS.forEach(([k]) =>
    $("f_" + k).addEventListener("input", (e) => {
      txt[k] = e.target.value;
      edited();
      renderCanvas();
    }),
  );
  FIELDS.forEach(([k]) => $("f_" + k).addEventListener("change", commit));
  $("texts").onclick = async (e) => {
    const b = e.target.closest("[data-regen]");
    if (!b || !adId || b.disabled) return;
    const k = { headline: "headline", tagline: "tagline", button: "cta", desc: "description" }[b.dataset.regen];
    const label = b.textContent;
    b.disabled = true;
    b.textContent = "Writing…";
    setSave("Asking the AI for new wording…");
    try {
      if (saveTimer) await saveNow();
      const ad = await api.rewriteText(adId, k);
      applyAd(ad);
      setSave("New text saved. Check it before you approve.");
    } catch (err) {
      setSave("");
      toast(errorText(err));
    } finally {
      b.textContent = label;
      syncFields();
    }
  };
  function syncFields() {
    const dis = phase !== "done";
    FIELDS.forEach(([k]) => {
      const f = $("f_" + k);
      if (f.value !== (txt[k] || "") && document.activeElement !== f) f.value = dis ? "" : txt[k];
      f.disabled = dis;
      f.placeholder = dis ? "Appears after you create your ad" : "";
      f.style.fontFamily = lang === "bn" ? "'Hind Siliguri'" : "";
    });
    document
      .querySelectorAll("[data-badge]")
      .forEach(
        (b) =>
          (b.textContent =
            copySource === "you"
              ? "Edited by you"
              : copySource === "basic"
                ? "Basic text"
                : copySource === "mixed"
                  ? "Partly AI, partly you"
                  : "Written by AI"),
      );
    document.querySelectorAll("[data-regen]").forEach((b) => (b.disabled = dis));
  }

  /* ---------- approval, banners, stepper ---------- */
  function renderApprove() {
    const a = approval();
    $("approve").disabled = !a.canApprove;
    $("approve").textContent = approved ? "Approved" : approving ? "Approving…" : "Approve";
    $("export").disabled = !a.canDownload;
    $("appHint").textContent = a.hint;
  }
  $("approve").onclick = async () => {
    if (!approval().canApprove) return;
    approving = true;
    renderApprove();
    try {
      const ad = await api.approveAd(adId);
      approved = !!ad.approved;
      toast("Ad approved. You can download it now.");
    } catch (e) {
      toast("Could not approve: " + errorWithRequestId(e));
    } finally {
      approving = false;
      renderStatus();
      renderApprove();
      renderStepper();
    }
  };
  let exporting = false;
  $("export").onclick = async () => {
    if (!approval().canDownload) return;
    exporting = true;
    const b = $("export"),
      label = b.textContent;
    b.textContent = "Preparing…";
    renderApprove();
    try {
      if (saveTimer) await saveNow();
      else if (saving) await saving; // the file must be the ad as it looks now
      const url = URL.createObjectURL(await api.downloadAd(adId)),
        a = document.createElement("a"); // the server sends it only while the approval is valid
      const slug =
        ($("pname").value.trim() || "ad")
          .toLowerCase()
          .replace(/[^a-z0-9\u0980-\u09ff]+/g, "-")
          .replace(/^-|-$/g, "") || "ad";
      a.href = url;
      a.download = `${slug}-${size}.png`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      toast("Downloaded to your device.");
    } catch (err) {
      toast("Could not download: " + errorWithRequestId(err));
    } finally {
      exporting = false;
      b.textContent = label;
      renderApprove();
    }
  };
  $("jump").onclick = (e) => {
    const b = e.target.closest("[data-go]");
    if (!b) return;
    const d = $(b.dataset.go);
    if (!d) return;
    d.open = true;
    d.scrollIntoView({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
      block: "start",
    });
  };
  function edited(silent) {
    refreshPost();
    scheduleSave();
    if (report) report = { ...report, current: false };
    if (approved) {
      approved = false;
      if (!silent) toast("Approval cancelled because you edited the ad.");
    }
    if (phase === "done") {
      renderStatus();
      renderApprove();
      renderBanners();
      renderStepper();
    }
  }
  function renderBanners() {
    $("banners").innerHTML = aiLimit ? `<div class="banner warn">Free AI limit reached, using basic text.</div>` : "";
  }
  function renderStepper() {
    const t = approved
      ? ["3 of 3", "Approve and download"]
      : phase === "done"
        ? ["2 of 3", "Check your ad and approve it"]
        : ["1 of 3", "Add your product"];
    $("stepLine").innerHTML = `Step <b>${t[0]}</b> · ${t[1]}`;
    $("cr").dataset.phase = phase;
  }

  /* ---------- states ---------- */
  function startProgress() {
    const m = ["Reading your details…", "Writing your headline…", "Writing the description…", "Running checks…"];
    progStep = 0;
    clearInterval(prog);
    const p = $("progress");
    p.hidden = false;
    p.textContent = m[0] + " (1 of 4)";
    prog = setInterval(() => {
      progStep = (progStep + 1) % 4;
      p.textContent = m[progStep] + ` (${progStep + 1} of 4)`;
    }, 650);
  }
  $("createBtn").onclick = () => createDraft();
  function setSave(msg, bad) {
    $("saveState").textContent = msg || "";
    $("saveState").style.color = bad ? "#b3261e" : "";
  }
  function setSavedPic(ad) {
    const a = $("savedPic");
    a.href = api.imageUrl(ad.id, ad.updated_at);
    a.hidden = false;
  }
  /* Show a draft that the server has: the page takes its words and choices from it, not from anything made up here. */
  /* The placement the server keeps: percentages of the picture, the same units the editor uses. */
  function buildLayout() {
    const out = { panel: panelOn, extras: [], ...(bgColor ? { bg_color: bgColor } : {}) };
    Object.entries(els).forEach(([k, e]) => {
      if (isExtra(k)) {
        if (!e.hidden && (txt[k] || "").trim())
          out.extras.push({
            id: k.slice(3, 23),
            text: (txt[k] || "").trim().slice(0, 200),
            x: e.x,
            y: e.y,
            w: e.w || 40,
            fs: e.fs,
            ...(e.color ? { color: e.color } : {}),
          });
        return;
      }
      const o =
        k === "photo"
          ? {
              x: e.x,
              y: e.y,
              w: e.w,
              h: e.h,
              ...(e.fx != null ? { fx: e.fx } : {}),
              ...(e.fy != null ? { fy: e.fy } : {}),
              ...(e.zoom > 1 ? { zoom: e.zoom } : {}),
            }
          : { x: e.x, y: e.y, fs: e.fs };
      if (k !== "photo" && e.w) o.w = e.w;
      if (e.color) o.color = e.color;
      if (e.fill && (k === "price" || k === "button")) o.fill = e.fill;
      if (e.hidden) o.hidden = true;
      out[k] = o;
    });
    return out;
  }
  function loadLayout(L) {
    if (!L) return;
    panelOn = L.panel !== false;
    bgColor = L.bg_color || null;
    Object.keys(PIECES).forEach((k) => {
      const o = L[k];
      if (!o || !els[k]) return;
      ["x", "y", "w", "h", "fs"].forEach((f) => {
        if (
          typeof o[f] === "number" &&
          (f !== "w" || els[k].w != null || k === "photo") &&
          (f !== "h" || k === "photo") &&
          (f !== "fs" || k !== "photo")
        )
          els[k][f] = o[f];
      });
      if (o.color) els[k].color = o.color;
      if (o.fill) els[k].fill = o.fill;
      if (o.hidden) els[k].hidden = true;
      if (k === "photo")
        ["fx", "fy", "zoom"].forEach((f) => {
          if (typeof o[f] === "number") els.photo[f] = o[f];
        });
    });
    (L.extras || []).forEach((x, i) => {
      const k = "ex_" + (x.id || "s" + i);
      els[k] = { x: x.x, y: x.y, w: x.w, fs: x.fs, ...(x.color ? { color: x.color } : {}) };
      txt[k] = x.text;
    });
  }
  function applyAd(ad) {
    adId = ad.id;
    productId = ad.product_id;
    copySource = ad.copy_source;
    txt = { headline: ad.headline, tagline: ad.tagline, button: ad.cta, desc: ad.description };
    size = ad.size;
    tpl = Math.max(
      TPL.findIndex((t) => t.n.toLowerCase() === ad.template),
      0,
    );
    bgAi = ad.background && ad.background.startsWith("ai:") ? ad.background : null;
    bg = BGS.findIndex((b) => b.k === ad.background);
    lang = ad.language;
    document.querySelectorAll("[data-lang]").forEach((x) => x.setAttribute("aria-pressed", x.dataset.lang === lang));
    document.documentElement.lang = lang === "bn" ? "bn" : "en";
    phase = "done";
    approved = !!ad.approved;
    report = null;
    ocrAck = false;
    sel = null;
    initEls();
    panelOn = true;
    bgColor = null;
    loadLayout(ad.layout);
    loadPost(ad.post);
    hist = [];
    hi = -1;
    setSavedPic(ad);
    setSave("Saved to your account.");
    renderAll();
    commit();
    try {
      history.replaceState(history.state, "", location.pathname + "?ad=" + ad.id);
    } catch (e) {}
  }
  async function createDraft() {
    if (creating) return;
    const name = $("pname").value.trim(),
      price = $("price").value.trim();
    if (!hasPhoto) {
      toast("Add a product photo first.");
      $("photo").focus();
      return;
    }
    if (!name) {
      toast("Enter the product name.");
      $("pname").focus();
      return;
    }
    if (!price) {
      toast("Enter the price.");
      $("price").focus();
      return;
    }
    creating = true;
    clearTimeout(saveTimer);
    setSave("");
    const before = phase;
    phase = "generating";
    approved = false;
    sel = null;
    startProgress();
    renderAll();
    try {
      const brand = await api.ensureBrand($("brand").value.trim() || "My brand");
      const product = await api.saveProduct(brand.id, {
        name,
        price,
        currency: $("cur").value,
        unit: $("unit").value,
        original_price: $("orig").value,
        key_features: feat,
        allowed_claims: claims,
      });
      brandId = brand.id;
      if (logoFile) {
        await api.uploadLogo(brand.id, logoFile);
        logoFile = null;
      }
      if (photoFile) await api.uploadPhoto(product.id, await prepareForUpload(photoFile)); // the original file (a big one is shrunk to a smaller copy first), never the cut-out
      const ad = await api.createAd(product.id, {
        size,
        template: TPL[tpl].n.toLowerCase(),
        background: bgKey(),
        language: lang,
      });
      clearInterval(prog);
      $("progress").hidden = true;
      productNote = false;
      applyAd(ad);
      void runChecks();
      toast(
        cutKept
          ? "Draft saved. The saved picture uses your original photo; the cut-out only shows in the preview for now."
          : "Draft saved to your account.",
      );
    } catch (e) {
      console.warn(e);
      phase = adId ? "done" : before === "done" ? "done" : "empty";
      setSave("Could not create the ad: " + errorText(e), true);
      toast("Could not create the ad.");
    } finally {
      creating = false;
      clearInterval(prog);
      $("progress").hidden = true;
      renderAll();
    }
  }
  /* Every edit is saved to the draft after a short pause. The server draws the ad again and cancels any approval. */
  function scheduleSave() {
    if (!adId || phase !== "done" || creating) return;
    clearTimeout(saveTimer);
    setSave("Saving…");
    saveTimer = setTimeout(saveNow, 900);
  }
  let saving = null;
  function saveNow() {
    saving = saveNow_();
    return saving;
  }
  async function saveNow_() {
    if (!adId || phase !== "done") return;
    clearTimeout(saveTimer);
    saveTimer = null;
    const mine = ++saveSeq,
      body = {
        size,
        template: TPL[tpl].n.toLowerCase(),
        background: bgKey(),
        layout: buildLayout(),
        post: buildPostSaved(),
      };
    [
      ["headline", "headline"],
      ["tagline", "tagline"],
      ["cta", "button"],
      ["description", "desc"],
    ].forEach(([k, f]) => {
      const v = (txt[f] || "").trim();
      if (v) body[k] = v;
    }); // an empty box is not sent, the server keeps the old words
    try {
      const ad = await api.updateAd(adId, body);
      if (mine !== saveSeq) return;
      copySource = ad.copy_source;
      approved = !!ad.approved;
      setSavedPic(ad);
      setSave("Saved to your account.");
      syncFields();
      if (!saveTimer) void runChecks();
    } catch (e) {
      if (mine !== saveSeq) return;
      setSave("Not saved: " + errorText(e), true);
    }
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && saveTimer) void saveNow();
  });
  /* Open a saved draft from the dashboard (?ad=ID): fill the form from the saved product and show the draft. */
  async function openDraft(id) {
    phase = "generating";
    renderAll();
    try {
      const ad = await api.getAd(id),
        p = await api.getProduct(ad.product_id),
        brands = await api.listBrands();
      $("pname").value = p.name;
      $("price").value = p.price == null ? "" : String(Number(p.price));
      $("cur").value = p.currency;
      $("orig").value = p.original_price == null ? "" : String(Number(p.original_price));
      $("unit").value = p.unit || "";
      {
        const b = brands.find((b) => b.id === p.brand_id) || {};
        $("brand").value = b.name || "";
        brandId = b.id || null;
        logoUrl = b.logo_path ? api.logoUrl(b.id) : null;
        setLogoUi();
      }
      feat.splice(0, feat.length, ...p.key_features);
      claims.splice(0, claims.length, ...p.allowed_claims);
      drawFeat();
      drawClaims(); // phase is not "done" yet, so this does not save anything
      photoUrl = api.photoUrl(p.id);
      hasPhoto = !!p.image_path;
      setThumb();
      applyAd(ad);
      report = await api.getVerification(ad.id).catch(() => null);
      renderStatus();
      renderApprove();
      renderStepper();
      void runChecks(); // the product may have changed since the last check (REG-016); the saved report shows until this answers
    } catch (e) {
      phase = "empty";
      renderAll();
      setSave("Could not open this ad: " + errorText(e), true);
    }
  }

  /* ---------- remove background (BiRefNet-lite in the browser; only when the user presses the button) ---------- */
  function dropCut() {
    if (cutKept) URL.revokeObjectURL(cutKept);
    if (cutPend) URL.revokeObjectURL(cutPend.url);
    cutKept = null;
    cutPend = null;
    cutBusy = false;
  }
  function renderCut() {
    const box = $("cut");
    box.hidden = !cutoutEnabled() || !cutoutSupported() || !hasPhoto || !photoFile;
    $("rmBg").hidden = !!(cutPend || cutKept);
    $("rmBg").disabled = cutBusy;
    $("cutPrev").hidden = !cutPend;
    if (cutPend) $("cutImg").src = cutPend.url;
    $("cutRevert").hidden = !cutKept;
  }
  function cutMsg(m) {
    $("cutMsg").textContent = m || "";
  }
  $("rmBg").onclick = async () => {
    if (!photoFile || cutBusy) return;
    cutBusy = true;
    renderCut();
    cutMsg("Getting ready… the first time can take a while.");
    const file = photoFile;
    try {
      const blob = await removeBackground(file, cutMsg);
      if (file !== photoFile) return; // the user picked another photo meanwhile
      cutPend = { blob, url: URL.createObjectURL(blob) };
      cutMsg("Is this the product you want to keep?");
    } catch (e) {
      console.warn(e);
      cutMsg(
        "Could not remove the background on this device (" +
          String((e && e.message) || e).slice(0, 140) +
          "). Your photo is unchanged.",
      );
    }
    cutBusy = false;
    renderCut();
  };
  $("cutKeep").onclick = () => {
    if (!cutPend) return;
    if (cutKept) URL.revokeObjectURL(cutKept);
    cutKept = cutPend.url;
    cutPend = null;
    cutMsg("Background removed. You can undo this.");
    setThumb();
    if (phase === "done") {
      edited();
    }
    renderCanvas();
    renderCut();
  };
  $("cutUndo").onclick = () => {
    if (!cutPend) return;
    URL.revokeObjectURL(cutPend.url);
    cutPend = null;
    cutMsg("Nothing changed.");
    renderCut();
  };
  $("cutRevert").onclick = () => {
    if (!cutKept) return;
    URL.revokeObjectURL(cutKept);
    cutKept = null;
    cutMsg("Back to your original photo.");
    setThumb();
    if (phase === "done") {
      edited();
    }
    renderCanvas();
    renderCut();
  };

  /* ---------- form ---------- */
  function setThumb() {
    $("thumb").innerHTML = hasPhoto
      ? photoSVG()
      : `<svg class="m-auto mt-5 h-6 w-6 opacity-60" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path d="M12 16V5M7 9l5-5 5 5M5 19h14"/></svg>`;
  }
  function takeFile(f) {
    if (!f || !f.type.startsWith("image/")) return;
    if (adId) toast("The new photo is used when you press “Create my ad” again.");
    dropCut();
    photoFile = f;
    photoUrl = URL.createObjectURL(f);
    hasPhoto = true;
    setThumb();
    renderCut();
    if (phase === "done") {
      edited();
    }
    renderCanvas(); /* TODO(P4-12): POST /products/{id}/photo */
  }
  $("photo").onchange = (e) => takeFile(e.target.files[0]);
  ["dragover", "drop"].forEach((ev) =>
    $("drop").addEventListener(ev, (e) => {
      e.preventDefault();
      if (ev === "drop") takeFile(e.dataTransfer.files[0]);
    }),
  );
  $("form").addEventListener("input", (e) => {
    if (["price", "cur", "orig", "unit", "brand", "pname"].includes(e.target.id)) {
      if (adId && !productNote) {
        productNote = true;
        toast("Product details are saved when you press “Create my ad” again.");
      }
      edited();
      renderCanvas();
    }
  });
  document.querySelectorAll("[data-lang]").forEach(
    (b) =>
      (b.onclick = () => {
        if (adId) {
          if (b.dataset.lang !== lang)
            toast("The language is chosen before the ad is written. Change it, then press “Create my ad” again.");
          return;
        }
        lang = b.dataset.lang;
        document.querySelectorAll("[data-lang]").forEach((x) => x.setAttribute("aria-pressed", x === b));
        document.documentElement.lang = lang === "bn" ? "bn" : "en";
        renderAll();
      }),
  );
  function chips(id, list, max, input, after) {
    const w = $(id),
      inp = $(input);
    const draw = () => {
      w.querySelectorAll(".chip").forEach((x) => x.remove());
      list.forEach((t, i) => {
        const s = document.createElement("span");
        s.className = "chip";
        s.innerHTML = `${esc(t)}<button type="button" data-i="${i}" aria-label="Remove ${esc(t)}">×</button>`;
        w.insertBefore(s, inp);
      });
      after();
    };
    inp.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === ",") && inp.value.trim()) {
        e.preventDefault();
        if (list.length >= max) {
          toast("You can add up to " + max + ".");
          return;
        }
        list.push(inp.value.trim());
        inp.value = "";
        draw();
      } else if (e.key === "Backspace" && !inp.value && list.length) {
        list.pop();
        draw();
      }
    });
    w.addEventListener("click", (e) => {
      const b = e.target.closest("[data-i]");
      if (b) {
        list.splice(+b.dataset.i, 1);
        draw();
        inp.focus();
      }
    });
    draw();
    return draw;
  }
  const drawFeat = chips("feat", feat, 20, "featIn", () => ($("featCnt").textContent = feat.length + "/20"));
  const drawClaims = chips("claims", claims, 20, "clIn", () => {
    if (phase === "done") edited();
  });

  /* ---------- tabs, toast, boot ---------- */
  let tt;
  function toast(m) {
    const t = $("toast");
    t.textContent = m;
    t.classList.add("on");
    clearTimeout(tt);
    tt = setTimeout(() => t.classList.remove("on"), 2600);
  }
  function renderAll() {
    refreshPost();
    renderBgs();
    renderAiBg();
    $("panelTog").checked = panelOn;
    renderStepper();
    renderStatus();
    renderBanners();
    renderPickers();
    renderCanvas();
    syncFields();
    renderApprove();
    renderTools();
    setThumb();
  }
  initEls();
  txt = { headline: "", tagline: "", button: "", desc: "" };
  renderAll();
  commit();

  (function () {
    var KEY = "adbanao-guide-hidden",
      back = document.getElementById("guide"),
      lastFocus = null,
      asked = false;
    function get() {
      try {
        return localStorage.getItem(KEY);
      } catch (e) {
        return null;
      }
    }
    function set(v) {
      try {
        localStorage.setItem(KEY, v);
      } catch (e) {
        /* storage unavailable */
      }
    }
    var STEPS = [
      [
        "Add your product",
        "Photo, name, price.",
        '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="11" r="2"/><path d="M21 16l-5-5-8 8"/>',
      ],
      [
        "AI writes the words",
        "Press Create my ad.",
        '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.7 1.8 1.8.7-1.8.7L19 20l-.7-1.8-1.8-.7 1.8-.7z"/>',
      ],
      ["Edit", "Drag, click text, undo.", '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>'],
      [
        "Approve and download",
        "Your final picture.",
        '<path d="M12 4v11"/><path d="M7 11l5 5 5-5"/><path d="M5 20h14"/>',
      ],
    ];
    function el(tag, cls, text) {
      var e = document.createElement(tag);
      if (cls) e.className = cls;
      if (text != null) e.textContent = text;
      return e;
    }
    function build() {
      back.textContent = "";
      var dlg = el("div", "gd-dlg"),
        never = el("input"),
        close = function () {
          set(never.checked ? "1" : "0");
          hide();
        };
      dlg.setAttribute("role", "dialog");
      dlg.setAttribute("aria-modal", "true");
      dlg.setAttribute("aria-labelledby", "gdT");
      var h = el("h2", null, "How to start");
      h.id = "gdT";
      dlg.appendChild(h);
      dlg.appendChild(el("p", "gd-sub", "Your ad is saved as a draft."));
      var ol = el("ol", "gd-list");
      STEPS.forEach(function (s, i) {
        var li = el("li"),
          d = el("div"),
          b = el("b", null, s[0]);
        d.appendChild(b);
        d.appendChild(el("span", "t", s[1]));
        var ic = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        ic.setAttribute("viewBox", "0 0 24 24");
        ic.setAttribute("class", "gd-ic");
        ic.setAttribute("aria-hidden", "true");
        ic.innerHTML = s[2];
        li.appendChild(ic);
        li.appendChild(d);
        ol.appendChild(li);
      });
      dlg.appendChild(ol);
      var foot = el("div", "gd-foot"),
        lab = el("label", "gd-chk");
      never.type = "checkbox";
      never.id = "gdNever";
      never.checked = get() === "1";
      lab.appendChild(never);
      lab.appendChild(el("span", null, "Don’t show this again"));
      var btns = el("div", "gd-btns"),
        skip = el("button", "btn-line", "Skip"),
        go = el("button", "btn", "Start");
      skip.type = "button";
      go.type = "button";
      go.id = "gdGo";
      skip.dataset.testid = "guide-skip";
      skip.addEventListener("click", close);
      go.addEventListener("click", close);
      btns.appendChild(skip);
      btns.appendChild(go);
      foot.appendChild(lab);
      foot.appendChild(btns);
      dlg.appendChild(foot);
      back.appendChild(dlg);
      back.onclick = function (e) {
        if (e.target === back) close();
      };
      back.onkeydown = function (e) {
        if (e.key === "Escape") {
          e.preventDefault();
          close();
        }
        if (e.key === "Tab") {
          var f = dlg.querySelectorAll("button, input"),
            a = f[0],
            z = f[f.length - 1];
          if (e.shiftKey && document.activeElement === a) {
            e.preventDefault();
            z.focus();
          } else if (!e.shiftKey && document.activeElement === z) {
            e.preventDefault();
            a.focus();
          }
        }
      };
    }
    function hide() {
      back.hidden = true;
      if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
    }
    function open() {
      lastFocus = document.activeElement;
      build();
      back.hidden = false;
      document.getElementById("gdGo").focus();
    }
    window.AdBanaoGuide = {
      open: open,
      maybeOpen: function () {
        if (asked) return;
        asked = true;
        if (get() !== "1") open();
      },
    };
    document.getElementById("guideBtn").addEventListener("click", open);
    if (window.__pageReady) window.AdBanaoGuide.maybeOpen();
  })();

  /* ---------- the logo ---------- */
  function setLogoUi() {
    const t = $("logoThumb");
    t.innerHTML = logoUrl ? `<img src="${logoUrl}" alt="">` : "+";
    $("logoName").textContent = logoUrl ? "Change your logo" : "Add your logo";
  }
  $("logoIn").onchange = async (e) => {
    const f = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!f || !f.type.startsWith("image/")) return;
    if (logoUrl && logoUrl.startsWith("blob:")) URL.revokeObjectURL(logoUrl);
    logoFile = f;
    logoUrl = URL.createObjectURL(f);
    setLogoUi();
    renderCanvas();
    if (adId && phase === "done") {
      // the ad already exists: store the logo now and draw the saved picture again
      try {
        const brand = await api.ensureBrand($("brand").value.trim() || "My brand");
        brandId = brand.id;
        await api.uploadLogo(brand.id, f);
        logoFile = null;
        await saveNow();
        setSave("Logo saved.");
      } catch (err) {
        setSave("Could not save the logo: " + errorText(err), true);
      }
    }
  };

  /* ---------- the post text (Facebook format and others), written from what the user entered ---------- */
  function postFacts() {
    return {
      headline: txt.headline || "",
      name: $("pname").value.trim() || "Your product",
      price: priceStr(),
      unit: $("unit").value.trim(),
      features: feat.slice(),
      variations: postInfo.variations,
      delivery: postInfo.delivery,
      order: postInfo.order,
      brand: $("brand").value.trim(),
      description: copySource === "basic" ? "" : txt.desc || "",
      lang,
    };
  }
  function refreshPost(force) {
    if (!$("postText")) return;
    const f = postFacts();
    PLATFORMS.forEach((p) => {
      if (force || !postDirty[p.id]) {
        postTexts[p.id] = buildPost(p.id, f);
        if (force) delete postDirty[p.id];
      }
    });
    $("postPlats").innerHTML = PLATFORMS.map(
      (p) =>
        `<button type="button" class="chip-btn" data-plat="${p.id}" aria-pressed="${p.id === postPlat}">${p.label}</button>`,
    ).join("");
    const ph = PLATFORMS.find((p) => p.id === postPlat);
    if ($("postHint")) $("postHint").textContent = ph ? ph.hint : "";
    if (document.activeElement !== $("postText")) $("postText").value = postTexts[postPlat] || "";
    fitPost();
  }
  $("secPost").addEventListener("toggle", () => fitPost());
  function fitPost() {
    const t = $("postText");
    if (!t) return;
    t.style.height = "auto";
    t.style.height = t.scrollHeight + 4 + "px";
  }
  function buildPostSaved() {
    const texts = {};
    Object.keys(postDirty).forEach((k) => {
      if (postDirty[k] && postTexts[k]) texts[k] = postTexts[k];
    });
    const info = {};
    Object.entries(postInfo).forEach(([k, v]) => {
      if (v && v.trim()) info[k] = v.trim().slice(0, 300);
    });
    return { texts, info };
  }
  function loadPost(p) {
    postTexts = {};
    postDirty = {};
    postInfo = { variations: "", delivery: "", order: "" };
    if (p) {
      Object.assign(postInfo, p.info || {});
      Object.entries(p.texts || {}).forEach(([k, v]) => {
        postTexts[k] = v;
        postDirty[k] = true;
      });
    }
    $("pVar").value = postInfo.variations;
    $("pDel").value = postInfo.delivery;
    $("pOrd").value = postInfo.order;
    refreshPost();
  }
  $("postPlats").onclick = (e) => {
    const b = e.target.closest("[data-plat]");
    if (!b) return;
    postPlat = b.dataset.plat;
    refreshPost();
  };
  $("postText").oninput = (e) => {
    fitPost();
    postTexts[postPlat] = e.target.value;
    postDirty[postPlat] = true;
    scheduleSave();
  };
  [
    ["pVar", "variations"],
    ["pDel", "delivery"],
    ["pOrd", "order"],
  ].forEach(([id, k]) => {
    $(id).oninput = (e) => {
      postInfo[k] = e.target.value;
      refreshPost();
      scheduleSave();
    };
  });
  $("postReset").onclick = () => {
    delete postDirty[postPlat];
    refreshPost();
    scheduleSave();
    toast("Written again from your details.");
  };
  $("postCopy").onclick = async () => {
    try {
      await navigator.clipboard.writeText($("postText").value);
      toast("Copied. Paste it into your post.");
    } catch (e) {
      $("postText").select();
      toast("Press Ctrl+C to copy.");
    }
  };
  $("form").addEventListener("input", () => refreshPost());
}
