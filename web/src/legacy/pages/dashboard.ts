/* oxlint-disable */
// @ts-nocheck
import { takeConfirmedNotice } from "@/lib/emailGate";
import { showNavAvatar } from "./adsApi";
/* The behaviour of the old dashboard.html page, copied unchanged. It is replaced piece by piece with React components. */
export function run(): void {
  /* Apply the saved theme and language before first paint (same keys as /next/). */
  (function () {
    var root = document.documentElement,
      th = null,
      lg = null;
    try {
      th = localStorage.getItem("adbanao-theme") || localStorage.getItem("theme");
      lg = localStorage.getItem("adbanao-lang");
    } catch (e) {}
    root.dataset.theme = th === "dark" ? "dark" : "light";
    root.lang = lg === "bn" ? "bn" : "en";
  })();

  (function () {
    "use strict";
    var $ = function (s, r) {
      return (r || document).querySelector(s);
    };
    var $$ = function (s, r) {
      return Array.prototype.slice.call((r || document).querySelectorAll(s));
    };
    var root = document.documentElement;
    var store = {
      get: function (k) {
        try {
          return localStorage.getItem(k);
        } catch (e) {
          return null;
        }
      },
      set: function (k, v) {
        try {
          localStorage.setItem(k, v);
        } catch (e) {}
      },
    };

    /* API address: same host name as the page, like auth/auth.js, so the sign-in cookie is sent. */
    var host = (window.location && window.location.hostname) || "localhost";
    if (!/^[\w.\-]+$/.test(host)) host = "localhost";
    var API =
      (window.ADBANAO_API != null
        ? window.ADBANAO_API
        : window.location.port === "5173"
          ? window.location.protocol + "//" + host + ":8000"
          : ""
      ).replace(/\/$/, "") + "/api/v1";
    function getJSON(path) {
      return fetch(API + path, { credentials: "include" }).then(function (res) {
        if (res.status === 401) {
          window.location.href = "/next/#signin";
          throw new Error("401");
        }
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      });
    }

    /* ---------------- Copy (English / Bangla) ---------------- */
    var I18N = {
      en: {
        "nav.features": "Features",
        "nav.how": "How it works",
        "nav.examples": "Examples",
        "nav.faq": "FAQ",
        "aria.lang": "Switch language",
        "aria.theme": "Switch between light and dark",
        "aria.menu": "Open menu",
        "aria.acct": "Account menu",
        "aria.more": "More options",
        dash: "Dashboard",
        "menu.create": "Create ad",
        "menu.profile": "Profile",
        "menu.admin": "Admin",
        "menu.out": "Sign out",
        hi: "Hi, {name}",
        hiPlain: "Your ads",
        sub: "Pick up where you left off, or start a new ad.",
        "tab.ads": "Ads",
        "tab.prods": "Products",
        "tab.brands": "Brands",
        "ph.ads": "Search your ads...",
        "ph.prods": "Search your products...",
        "ph.brands": "Search your brands...",
        search: "Search",
        new: "New ad",
        "s.ok": "Approved",
        "s.fix": "Needs fix",
        "s.dr": "Draft",
        "s.ver": "Verified",
        ago: "2h ago",
        "m.open": "Open",
        "m.dup": "Duplicate",
        "m.del": "Delete",
        emailOk: "Email confirmed. You can create ads now.",
        none: "No results found.",
        loading: "Loading…",
        err: "Could not load this list. Check your connection and try again.",
        noProds: "You have no products yet.",
        noBrands: "You have no brands yet.",
        "ads.n": "{n} ads",
        "prods.n": "{n} products",
        noprice: "No price yet",
        "t.new": "Opening the ad maker…",
        "t.sample": "These are sample ads. Saved ads are coming soon.",
        "t.del": "Ad deleted",
        "t.dup": "Ad duplicated",
        "foot.ads": "Showing your saved ads.",
        noAds: "You have no ads yet.",
        "foot.live": "Showing your saved data.",
        "foot.privacy": "Privacy",
        "foot.terms": "Terms",
        "foot.limits": "Limits",
      },
      bn: {
        "nav.features": "ফিচার",
        "nav.how": "কীভাবে কাজ করে",
        "nav.examples": "উদাহরণ",
        "nav.faq": "প্রশ্নোত্তর",
        "aria.lang": "ভাষা পরিবর্তন করুন",
        "aria.theme": "লাইট ও ডার্ক মোড পরিবর্তন করুন",
        "aria.menu": "মেনু খুলুন",
        "aria.acct": "অ্যাকাউন্ট মেনু",
        "aria.more": "আরও অপশন",
        dash: "ড্যাশবোর্ড",
        "menu.create": "বিজ্ঞাপন তৈরি",
        "menu.profile": "প্রোফাইল",
        "menu.admin": "অ্যাডমিন",
        "menu.out": "সাইন আউট",
        hi: "হ্যালো, {name}",
        hiPlain: "আপনার বিজ্ঞাপন",
        sub: "যেখানে থেমেছিলেন সেখান থেকে শুরু করুন, অথবা নতুন বিজ্ঞাপন বানান।",
        "tab.ads": "বিজ্ঞাপন",
        "tab.prods": "পণ্য",
        "tab.brands": "ব্র্যান্ড",
        "ph.ads": "আপনার বিজ্ঞাপন খুঁজুন...",
        "ph.prods": "আপনার পণ্য খুঁজুন...",
        "ph.brands": "আপনার ব্র্যান্ড খুঁজুন...",
        search: "খুঁজুন",
        new: "নতুন বিজ্ঞাপন",
        "s.ok": "অনুমোদিত",
        "s.fix": "ঠিক করতে হবে",
        "s.dr": "খসড়া",
        "s.ver": "যাচাই হয়েছে",
        ago: "২ ঘণ্টা আগে",
        "m.open": "খুলুন",
        "m.dup": "কপি করুন",
        "m.del": "মুছুন",
        emailOk: "ইমেইল নিশ্চিত হয়েছে। এখন আপনি বিজ্ঞাপন তৈরি করতে পারেন।",
        none: "কিছু পাওয়া যায়নি।",
        loading: "লোড হচ্ছে…",
        err: "তালিকাটি লোড করা যায়নি। সংযোগ দেখে আবার চেষ্টা করুন।",
        noProds: "আপনার এখনও কোনো পণ্য নেই।",
        noBrands: "আপনার এখনও কোনো ব্র্যান্ড নেই।",
        "ads.n": "{n}টি বিজ্ঞাপন",
        "prods.n": "{n}টি পণ্য",
        noprice: "এখনও দাম নেই",
        "t.new": "বিজ্ঞাপন তৈরির পাতা খুলছে…",
        "t.sample": "এগুলো নমুনা বিজ্ঞাপন। সংরক্ষিত বিজ্ঞাপন শীঘ্রই আসছে।",
        "t.del": "বিজ্ঞাপন মুছে ফেলা হয়েছে",
        "t.dup": "বিজ্ঞাপন কপি হয়েছে",
        "foot.ads": "আপনার সংরক্ষিত বিজ্ঞাপন দেখানো হচ্ছে।",
        noAds: "আপনার এখনও কোনো বিজ্ঞাপন নেই।",
        "foot.live": "আপনার সংরক্ষিত তথ্য দেখানো হচ্ছে।",
        "foot.privacy": "গোপনীয়তা",
        "foot.terms": "শর্তাবলী",
        "foot.limits": "সীমা",
      },
    };
    var lang = store.get("adbanao-lang") === "bn" ? "bn" : "en";
    function t(k, v) {
      var s = (I18N[lang] && I18N[lang][k]) || I18N.en[k] || k;
      if (v)
        Object.keys(v).forEach(function (a) {
          s = s.split("{" + a + "}").join(v[a]);
        });
      return s;
    }
    var nf = function (n) {
      return lang === "bn" ? Number(n).toLocaleString("bn-BD") : Number(n).toLocaleString("en-US");
    };

    function esc(s) {
      return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    }
    function art(bg, c) {
      return (
        "data:image/svg+xml," +
        encodeURIComponent(
          '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" fill="' +
            bg +
            '"/><circle cx="60" cy="60" r="28" fill="' +
            c +
            '"/></svg>',
        )
      );
    }
    var PALETTE = [
      ["#EBDBC2", "#2E5B40"],
      ["#DEDFEC", "#262A33"],
      ["#cfe0bd", "#2f6b45"],
      ["#F2EADB", "#E8B58F"],
      ["#b9cfa0", "#c8641d"],
    ];
    var artFor = function (id) {
      var p = PALETTE[Math.abs(id) % PALETTE.length];
      return art(p[0], p[1]);
    };

    /* ---------------- State ---------------- */
    var user = null,
      tab = "ads",
      q = "";
    var ADS = null,
      adsErr = false; /* null = not loaded yet; each ad: { id, n: product name, h: headline, s: status, v: version, d: created } */
    var STATUS = { draft: "dr", needs_fix: "fix", verified: "ver", approved: "ok" };
    var IC = { ok: "✓", ver: "✓", fix: "⚑", dr: "○" };
    var DATA = { prods: null, brands: null, err: { prods: false, brands: false } }; /* null = not loaded yet */

    /* ---------------- Page ---------------- */
    function firstName() {
      return ((user && (user.display_name || user.email)) || "").trim().split(/\s+/)[0];
    }

    function render() {
      var title = user ? t("hi", { name: esc(firstName()) }) : t("hiPlain");
      $("#db").innerHTML =
        "<h1>" +
        title +
        '</h1><p class="sub">' +
        t("sub") +
        "</p>" +
        stats() +
        '<div class="tabs" role="tablist">' +
        [
          ["ads", "▣"],
          ["prods", "◧"],
          ["brands", "◈"],
        ]
          .map(function (x) {
            return (
              '<button class="tab" role="tab" data-tab="' +
              x[0] +
              '" data-testid="tab-' +
              x[0] +
              '" aria-selected="' +
              (tab === x[0]) +
              '">' +
              x[1] +
              " " +
              t("tab." + x[0]) +
              "</button>"
            );
          })
          .join("") +
        "</div>" +
        '<div class="bar"><label class="search"><span aria-hidden="true">⌕</span><input id="q" type="search" value="' +
        esc(q) +
        '" placeholder="' +
        esc(t("ph." + tab)) +
        '" aria-label="' +
        esc(t("search")) +
        '"></label>' +
        '<button class="btn" id="new" data-testid="new-ad" type="button">＋ ' +
        t("new") +
        "</button></div>" +
        '<div id="g"></div>' +
        '<div class="foot"><span>' +
        t(tab === "ads" ? "foot.ads" : "foot.live") +
        "</span><span>" +
        '<a href="/next/privacy" target="_blank" rel="noopener">' +
        t("foot.privacy") +
        "</a> · " +
        '<a href="/next/terms" target="_blank" rel="noopener">' +
        t("foot.terms") +
        "</a> · " +
        t("foot.limits") +
        "</span></div>";
      grid();
    }

    function stats() {
      var list = ADS || [];
      var n = function (f) {
        return list.filter(f).length;
      };
      var tile = function (cls, icon, num, label) {
        return (
          '<div class="stat ' +
          cls +
          '"><span class="ic" aria-hidden="true">' +
          icon +
          "</span><b>" +
          nf(num) +
          "</b><span>" +
          label +
          "</span></div>"
        );
      };
      return (
        '<div class="stats">' +
        tile("s-all", "▣", list.length, t("tab.ads")) +
        tile(
          "s-ok",
          "✓",
          n(function (a) {
            return a.s === "ok" || a.s === "ver";
          }),
          t("s.ok"),
        ) +
        tile(
          "s-fix",
          "⚑",
          n(function (a) {
            return a.s === "fix";
          }),
          t("s.fix"),
        ) +
        tile(
          "s-dr",
          "○",
          n(function (a) {
            return a.s === "dr";
          }),
          t("s.dr"),
        ) +
        "</div>"
      );
    }

    function match(s) {
      return String(s).toLowerCase().indexOf(q.toLowerCase()) !== -1;
    }
    function empty(msg) {
      return '<div class="empty">' + msg + "</div>";
    }

    function grid() {
      var g = $("#g");
      if (!g) return;
      if (tab === "ads") {
        if (adsErr) {
          g.innerHTML = empty(t("err"));
          return;
        }
        if (ADS === null) {
          g.innerHTML = empty(t("loading"));
          return;
        }
        var ads = ADS.filter(function (a) {
          return match(a.n + " " + a.h);
        });
        g.innerHTML = ads.length
          ? '<div class="grid">' + ads.map(adCard).join("") + "</div>"
          : empty(ADS.length ? t("none") : t("noAds") + ' <a href="/next/create">' + t("new") + "</a>");
        return;
      }
      var rows = DATA[tab];
      if (DATA.err[tab]) {
        g.innerHTML = empty(t("err"));
        return;
      }
      if (rows === null) {
        g.innerHTML = empty(t("loading"));
        return;
      }
      if (tab === "prods") {
        var names = {};
        (DATA.brands || []).forEach(function (b) {
          names[b.id] = b.name;
        });
        var ps = rows.filter(function (p) {
          return match(p.name + " " + (names[p.brand_id] || ""));
        });
        if (!ps.length) {
          g.innerHTML = empty(rows.length ? t("none") : t("noProds") + ' <a href="/next/create">' + t("new") + "</a>");
          return;
        }
        g.innerHTML =
          '<div class="grid">' +
          ps
            .map(function (p) {
              var price =
                p.price == null
                  ? t("noprice")
                  : (p.currency === "BDT" ? "৳" : esc(p.currency) + " ") + nf(Number(p.price));
              return (
                '<div class="card" data-testid="product-card"><img class="th" alt="" src="' +
                artFor(p.id) +
                '"><div class="ct"><div><p class="nm" data-testid="card-name">' +
                esc(p.name) +
                '</p><span class="meta">' +
                esc(names[p.brand_id] || "") +
                '</span></div><span class="meta">' +
                price +
                (p.unit ? " · " + esc(p.unit) : "") +
                "</span></div></div>"
              );
            })
            .join("") +
          "</div>";
        return;
      }
      var counts = {};
      (DATA.prods || []).forEach(function (p) {
        counts[p.brand_id] = (counts[p.brand_id] || 0) + 1;
      });
      var bs = rows.filter(function (b) {
        return match(b.name);
      });
      if (!bs.length) {
        g.innerHTML = empty(rows.length ? t("none") : t("noBrands"));
        return;
      }
      g.innerHTML =
        '<div class="grid">' +
        bs
          .map(function (b) {
            var sw = (b.primary_colors || [])
              .concat(b.secondary_colors || [])
              .slice(0, 6)
              .map(function (c) {
                return '<i style="background:' + esc(c) + '"></i>';
              })
              .join("");
            return (
              '<div class="card"><div class="ct"><div><p class="nm">' +
              esc(b.name) +
              '</p><span class="meta">' +
              t("prods.n", { n: nf(counts[b.id] || 0) }) +
              "</span></div>" +
              (sw ? '<div class="swatches" aria-hidden="true">' + sw + "</div>" : "") +
              "</div></div>"
            );
          })
          .join("") +
        "</div>";
    }

    function adCard(a) {
      var when = a.d
        ? new Date(a.d).toLocaleDateString(lang === "bn" ? "bn-BD" : "en-GB", {
            day: "numeric",
            month: "short",
            year: "numeric",
          })
        : "";
      return (
        '<div class="card click" data-testid="ad-card" data-open="' +
        a.id +
        '" tabindex="0" role="link"><img class="th" alt="" src="' +
        API +
        "/ads/" +
        a.id +
        "/image?v=" +
        encodeURIComponent(a.v) +
        '"><div class="ct"><div><p class="nm">' +
        esc(a.n) +
        '</p><span class="meta">' +
        esc(a.h) +
        (when ? " · " + esc(when) : "") +
        "</span></div>" +
        '<div class="row2"><span class="st ' +
        a.s +
        '">' +
        IC[a.s] +
        " " +
        t("s." + a.s) +
        "</span></div></div></div>"
      );
    }

    function loadAds() {
      getJSON("/ads?limit=200")
        .then(function (rows) {
          ADS = rows.map(function (a) {
            return {
              id: a.id,
              n: a.product_name,
              h: a.headline || "",
              s: STATUS[a.status] || "dr",
              v: a.updated_at,
              d: a.created_at,
            };
          });
          adsErr = false;
        })
        .catch(function (e) {
          if (e.message !== "401") {
            adsErr = true;
            ADS = ADS || [];
          }
        })
        .then(function () {
          render();
        });
    }
    function loadLists() {
      loadAds();
      getJSON("/brands?limit=200")
        .then(function (b) {
          DATA.brands = b;
          DATA.err.brands = false;
        })
        .catch(function (e) {
          if (e.message !== "401") {
            DATA.err.brands = true;
            DATA.brands = DATA.brands || [];
          }
        })
        .then(function () {
          return getJSON("/products?limit=200");
        })
        .then(function (p) {
          DATA.prods = p;
          DATA.err.prods = false;
        })
        .catch(function (e) {
          if (e.message !== "401") {
            DATA.err.prods = true;
            DATA.prods = DATA.prods || [];
          }
        })
        .then(function () {
          if (tab !== "ads") grid();
        });
    }

    /* ---------------- Header, language, theme ---------------- */
    function applyLang() {
      root.lang = lang;
      $$("[data-i18n]").forEach(function (e) {
        e.textContent = t(e.dataset.i18n);
      });
      $$("[data-i18n-aria]").forEach(function (e) {
        e.setAttribute("aria-label", t(e.dataset.i18nAria));
      });
      $$("[data-l]").forEach(function (s) {
        s.classList.toggle("on", s.dataset.l === lang);
      });
      if (user) $("#avatarBtn").setAttribute("aria-label", t("aria.acct") + ": " + user.email);
      render();
    }
    $("#langBtn").addEventListener("click", function () {
      lang = lang === "en" ? "bn" : "en";
      store.set("adbanao-lang", lang);
      applyLang();
    });

    var themeBtn = $("#themeBtn");
    function syncTheme() {
      themeBtn.dataset.mode = root.dataset.theme === "dark" ? "dark" : "light";
    }
    themeBtn.addEventListener("click", function () {
      var next = root.dataset.theme === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      store.set("adbanao-theme", next);
      store.set("theme", next); /* /next/profile and /next/create read this older key */
      syncTheme();
    });
    syncTheme();

    var menuBtn = $("#menuBtn"),
      mobileNav = $("#mobileNav");
    function setMenu(open) {
      mobileNav.hidden = !open;
      menuBtn.setAttribute("aria-expanded", String(open));
      $("#menuIcon").innerHTML = open ? '<path d="M6 6l12 12M18 6L6 18"/>' : '<path d="M4 7h16M4 12h16M4 17h16"/>';
    }
    menuBtn.addEventListener("click", function () {
      setMenu(mobileNav.hidden);
    });
    mobileNav.addEventListener("click", function (e) {
      if (e.target.closest("a")) setMenu(false);
    });

    function closeAvatar() {
      $("#avatarMenu").hidden = true;
      $("#avatarBtn").setAttribute("aria-expanded", "false");
    }
    $("#avatarBtn").addEventListener("click", function (e) {
      e.stopPropagation();
      var m = $("#avatarMenu");
      m.hidden = !m.hidden;
      this.setAttribute("aria-expanded", String(!m.hidden));
    });
    function signout() {
      AdBanaoAuth.logout()
        .catch(function () {})
        .then(function () {
          window.location.href = "/next/";
        });
    }
    $("#avOut").addEventListener("click", signout);
    $("#mobOut").addEventListener("click", signout);

    /* ---------------- Cards, menus, toast ---------------- */
    function closeMenus() {
      $$(".mnu").forEach(function (m) {
        m.remove();
      });
    }
    var toastTimer;
    function toast(m) {
      var el = $("#toast");
      el.textContent = m;
      el.classList.add("show");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(function () {
        el.classList.remove("show");
      }, 2500);
    }

    document.addEventListener("input", function (e) {
      if (e.target.id === "q") {
        q = e.target.value;
        grid();
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        closeMenus();
        closeAvatar();
      }
      if (e.key === "Enter" && e.target.matches && e.target.matches("[data-open]"))
        window.location.href = "/next/create?ad=" + e.target.dataset.open;
    });
    document.addEventListener("click", function (e) {
      var tg = e.target;
      if (!tg.closest("#avatarWrap")) closeAvatar();
      var tb = tg.closest("[data-tab]");
      if (tb) {
        tab = tb.dataset.tab;
        q = "";
        render();
        return;
      }
      if (tg.closest("#new")) {
        window.location.href = "/next/create";
        return;
      }
      var op = tg.closest("[data-open]");
      if (op) {
        window.location.href = "/next/create?ad=" + op.dataset.open;
        return;
      }
      closeMenus();
    });

    /* ---------------- Start: must be signed in ---------------- */
    applyLang(); /* paints the page shell and text right away */
    AdBanaoAuth.requireUser("/next/#signin")
      .then(function (u) {
        user = u;
        var ch = (Array.from(u.display_name || u.email || "?")[0] || "?").toUpperCase();
        showNavAvatar($("#avatarBtn"), u);
        $("#avatarBtn").textContent = ch;
        $("#avatarBtn").title = (u.display_name || "") + " (" + u.email + ")";
        $("#avName").textContent = u.display_name || u.email;
        $("#avEmail").textContent = u.email;
        var admin = u.role === "admin";
        $("#avAdmin").hidden = !admin;
        $("#mobAdmin").hidden = !admin;
        $("#avatarWrap").classList.add("on");
        $("#dashBtn").classList.add("on");
        $("#db").hidden = false;
        applyLang();
        loadLists();
        if (takeConfirmedNotice()) toast(t("emailOk"));
      })
      .catch(function (err) {
        if (err && err.status === 401) return; /* requireUser is already redirecting to sign-in */
        $("#db").hidden = false;
        $("#db").innerHTML = '<div class="empty">' + esc(t("err")) + "</div>";
      });
  })();
}
