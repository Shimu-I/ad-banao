/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the old home page (frontend/index.html), copied unchanged: the editable demo,
   checks, language and theme switches, sign-in screen and avatar menu. It works on the markup in
   home.html by element id. It is replaced section by section when each part moves to React. */
import { I18N } from "../pages/home/copy";
import { CLAIMS, EXAMPLES, MISSPELL, OPOS, ORDER, PHOTOS } from "../pages/home/demo";
import { showNavAvatar } from "./pages/adsApi";
// the words and sample data are shared with the React home page (pages/home), so both copies always match
export function runLegacyHome(): void {
  {
    // A refresh always starts at the top (the hero), not where the page was scrolled before or at an old #section.
    try {
      history.scrollRestoration = "manual";
    } catch (e) {}
    if (location.hash && location.hash !== "#signin" && location.hash !== "#signup") {
      try {
        history.replaceState(null, "", location.pathname + location.search);
      } catch (e) {}
    }
    if (location.hash !== "#signin" && location.hash !== "#signup") window.scrollTo(0, 0);

    (() => {
      "use strict";
      const $ = (s, r = document) => r.querySelector(s);
      const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
      const wait = (ms) => new Promise((r) => setTimeout(r, ms));
      const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
      const store = {
        get(k) {
          try {
            return localStorage.getItem(k);
          } catch (e) {
            return null;
          }
        },
        set(k, v) {
          try {
            localStorage.setItem(k, v);
          } catch (e) {
            /* storage unavailable */
          }
        },
      };

      /* ---------------- Copy (English / Bangla) ---------------- */
      let lang = store.get("adbanao-lang") === "bn" ? "bn" : "en";
      const t = (k, v) => {
        let s = (I18N[lang] && I18N[lang][k]) ?? I18N.en[k] ?? k;
        if (v) for (const [a, b] of Object.entries(v)) s = s.split("{" + a + "}").join(b);
        return s;
      };

      /* ---------------- Product art (frame 200 x 260) ---------------- */
      const diamonds = (x, y0, n, st, c) =>
        Array.from({ length: n }, (_, i) => `<path d="M${x} ${y0 + i * st - 4}l3 4-3 4-3-4z" fill="${c}"/>`).join("");
      const branch = (x, y, r, s, c) => {
        const L = (px, py, a, k) =>
          `<g transform="translate(${px} ${py}) rotate(${a}) scale(${k})"><path d="M0 0C6-10 20-12 30 0C20 12 6 10 0 0Z" fill="${c}"/></g>`;
        return (
          `<g transform="translate(${x} ${y}) rotate(${r}) scale(${s})" opacity=".7"><path d="M0 0C6-30 22-60 50-90" fill="none" stroke="${c}" stroke-width="2.4" stroke-linecap="round"/>` +
          `${L(6, -24, -150, 1)}${L(8, -24, -20, 1)}${L(18, -48, -160, 1.1)}${L(20, -48, -30, 1.1)}${L(34, -70, -165, 1)}${L(36, -70, -40, 1)}${L(50, -90, -70, 1.1)}</g>`
        );
      };
      const PRODUCT = {
        panjabi: () => `
      <path d="M100 24V13a7 7 0 1 1 7 7" fill="none" stroke="#8C7550" stroke-width="3" stroke-linecap="round"/>
      <path d="M100 24L16 63Q10 67 18 68H182Q190 67 184 63Z" fill="none" stroke="#B99B6B" stroke-width="4" stroke-linejoin="round"/>
      <g transform="rotate(2 100 150)">
        <path d="M50 66L82 58Q100 74 118 58L150 66L194 172L170 186L152 152L148 254Q100 266 52 254L48 152L30 186L6 172Z" fill="#2E5B40" stroke="#1F4430" stroke-width="2" stroke-linejoin="round"/>
        <path d="M100 68L150 66L194 172L170 186L152 152L148 254Q124 260 100 262Z" fill="#000" opacity=".1"/>
        <path d="M82 58Q100 76 118 58V72Q100 90 82 72Z" fill="#24503A" stroke="#1F4430" stroke-width="1.5"/>
        <rect x="82" y="72" width="36" height="124" fill="#27513A"/>
        <path d="M92 74V196M108 74V196" stroke="#C5D6AE" stroke-width="1.3"/>
        ${diamonds(87, 86, 8, 14, "#C5D6AE")}${diamonds(100, 86, 8, 14, "#C5D6AE")}${diamonds(113, 86, 8, 14, "#C5D6AE")}
        <path d="M58 102h22v28H58z" fill="none" stroke="#3E7455" stroke-width="2"/>
        <path d="M10 170L32 184M190 170L168 184" stroke="#3E7455" stroke-width="2" stroke-linecap="round"/>
        <path d="M64 152Q70 202 66 252M136 152Q130 202 134 252" stroke="#000" opacity=".08" stroke-width="3" fill="none"/>
      </g>`,
        cake: () => `
      <g transform="translate(0 8)">
        <ellipse cx="100" cy="222" rx="94" ry="17" fill="#EDE7DA" stroke="#CFC6B3" stroke-width="2"/>
        <ellipse cx="100" cy="220" rx="70" ry="10" fill="#D9D1C0"/>
        <path d="M34 150V204Q100 222 166 204V150Z" fill="#6A432E"/>
        <path d="M34 112V156Q100 172 166 156V112Z" fill="#F5E9CC"/>
        <path d="M34 112V124Q100 140 166 124V112Z" fill="#E9D8AE" opacity=".6"/>
        <ellipse cx="100" cy="112" rx="66" ry="16" fill="#FBF3DD"/>
        <path d="M36 114Q42 140 50 120Q56 146 66 124Q74 118 80 126Q90 118 100 124Q112 118 120 126Q132 136 140 122Q150 150 158 122Q162 118 164 114Q140 134 100 134Q60 134 36 114Z" fill="#B3243D" opacity=".8"/>
        <circle cx="70" cy="102" r="11" fill="#C8344A"/><circle cx="130" cy="104" r="11" fill="#C8344A"/><circle cx="100" cy="94" r="11" fill="#D9485D"/>
        <circle cx="87" cy="106" r="9" fill="#A81F3B"/><circle cx="114" cy="108" r="9" fill="#A81F3B"/>
        <circle cx="56" cy="110" r="8" fill="#3B4C8F"/><circle cx="146" cy="108" r="8" fill="#3B4C8F"/><circle cx="100" cy="110" r="8" fill="#44579C"/>
        <g fill="#F5E5B8"><circle cx="66" cy="100" r="1.3"/><circle cx="74" cy="104" r="1.3"/><circle cx="126" cy="102" r="1.3"/><circle cx="134" cy="106" r="1.3"/><circle cx="97" cy="92" r="1.3"/><circle cx="104" cy="96" r="1.3"/></g>
        <path d="M94 82c6-10 16-10 22 0c-8 4-14 4-22 0z" fill="#4F8A4A"/>
      </g>`,
        beauty: () => `
      <g>
        <path d="M150 218C140 170 146 120 168 78" fill="none" stroke="#5E8F55" stroke-width="3" stroke-linecap="round"/>
        <path d="M152 190c-22-4-30-22-26-40c20 4 30 20 26 40z" fill="#7FA866"/><path d="M158 150c22-6 30-26 24-44c-20 6-28 24-24 44z" fill="#8FB77A"/><path d="M164 112c-18-8-22-26-14-40c16 8 20 24 14 40z" fill="#6E9A5C"/>
        <rect x="-40" y="214" width="280" height="60" fill="#E7DBC5"/>
        <ellipse cx="96" cy="216" rx="80" ry="8" fill="#000" opacity=".08"/>
        <rect x="62" y="98" width="46" height="118" rx="12" fill="#F2C4A4"/><rect x="68" y="106" width="8" height="100" rx="4" fill="#fff" opacity=".35"/>
        <rect x="78" y="80" width="14" height="20" fill="#F7EFE2"/><rect x="70" y="64" width="30" height="10" rx="4" fill="#F7EFE2"/><rect x="96" y="66" width="22" height="6" rx="3" fill="#F7EFE2"/>
        <rect x="68" y="142" width="34" height="40" rx="4" fill="#FBF4E8"/><g fill="#C9A98A"><rect x="73" y="150" width="24" height="3"/><rect x="73" y="158" width="18" height="3"/><rect x="73" y="166" width="22" height="3"/></g>
        <rect x="118" y="154" width="40" height="62" rx="9" fill="#E8B58F"/><rect x="124" y="142" width="28" height="14" rx="3" fill="#F7EFE2"/><rect x="124" y="170" width="28" height="20" rx="3" fill="#FBF4E8"/>
        <rect x="14" y="188" width="46" height="28" rx="6" fill="#E6D2B6"/><rect x="12" y="178" width="50" height="12" rx="4" fill="#F7EFE2"/>
      </g>`,
        phones: () => `
      <g transform="translate(0 18)">
        <ellipse cx="100" cy="216" rx="80" ry="10" fill="#000" opacity=".12"/>
        <path d="M34 152C34 54 166 54 166 152" fill="none" stroke="#262A33" stroke-width="14" stroke-linecap="round"/>
        <path d="M44 142C46 70 154 70 156 142" fill="none" stroke="#454B58" stroke-width="3" stroke-linecap="round" opacity=".7"/>
        <rect x="14" y="122" width="40" height="86" rx="20" fill="#2B2F38"/><rect x="40" y="130" width="20" height="70" rx="10" fill="#1B1D23"/>
        <rect x="146" y="122" width="40" height="86" rx="20" fill="#2B2F38"/><rect x="140" y="130" width="20" height="70" rx="10" fill="#1B1D23"/>
        <path d="M24 142v38M176 142v38" stroke="#4A5060" stroke-width="3" stroke-linecap="round"/>
      </g>`,
      };
      const LEAF_COLOR = { panjabi: "#7E9763", cake: "#8CA36A", beauty: "#7FA866", phones: "#8FA0A8" };
      const adLeavesSvg = (art) => branch(280, 78, -8, 1.1, LEAF_COLOR[art]) + branch(18, 312, -2, 1, LEAF_COLOR[art]);
      const adArtSvg = (art) =>
        `<svg viewBox="0 0 200 260" preserveAspectRatio="xMaxYMax meet" style="width:100%;height:100%;display:block">${PRODUCT[art]()}</svg>`;
      const CARD_BG = {
        panjabi: ["#EBDBC2", "#C9AC88"],
        cake: ["#80563A", "#38231A"],
        beauty: ["#F2EADB", "#D6C7AE"],
        phones: ["#DEDFEC", "#B7BAD0"],
      };
      const cardArtSvg = (art) => {
        const [a, b] = CARD_BG[art];
        let extra = "";
        if (art === "cake")
          extra =
            '<g fill="#F2B15B" opacity=".25"><circle cx="40" cy="40" r="22"/><circle cx="262" cy="52" r="30"/><circle cx="236" cy="150" r="18"/></g>';
        if (art === "panjabi")
          extra =
            '<rect x="214" y="0" width="86" height="188" fill="#fff" opacity=".14"/><rect x="0" y="150" width="300" height="38" fill="#B89A74" opacity=".35"/>';
        if (art === "beauty")
          extra =
            '<g transform="translate(230 188) rotate(-80) scale(1.1)"><path d="M0 0C28-34 88-38 120 0C88 38 28 34 0 0Z" fill="#7FA866" opacity=".55"/></g>';
        if (art === "phones") extra = '<circle cx="230" cy="40" r="60" fill="#fff" opacity=".25"/>';
        return `<svg viewBox="0 0 300 188" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs><linearGradient id="cg-${art}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="300" height="188" fill="url(#cg-${art})"/>${extra}<g transform="translate(80 4) scale(.7)">${PRODUCT[art]()}</g></svg>`;
      };

      /* ---------------- Checks ---------------- */
      const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
      const fmt = (n) => n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
      function parsePrice(s) {
        const c = String(s)
          .replace(/[০-৯]/g, (d) => BN_DIGITS.indexOf(d))
          .replace(/৳|tk\.?|[,\s]/gi, "");
        if (!/^(?:\d+(?:\.\d+)?|\.\d+)$/.test(c)) return Number.NaN;
        return Number(c);
      }

      /* ---------------- Elements & state ---------------- */
      const ad = $("#ad");
      const els = { name: $("#adName"), feature: $("#adFeature"), price: $("#adPrice") };
      const inputs = {
        name: $("#fName"),
        price: $("#fPrice"),
        feature: $("#fFeature"),
        adprice: $("#fAdPrice"),
        slider: $("#fSlider"),
      };
      const ui = {
        status: $("#status"),
        statusMsg: $("#statusMsg"),
        statusIcon: $("#statusIcon"),
        list: $("#checkList"),
        detailsBtn: $("#detailsBtn"),
        approve: $("#approveBtn"),
        approveLabel: $("#approveLabel"),
        approveHint: $("#approveHint"),
        copy: $("#copyBtn"),
        check: $("#checkBtn"),
        checkLabel: $("#checkLabel"),
      };
      const state = { art: "panjabi", checked: false, approved: false, busy: false, detailsOpen: false };
      let touring = false;
      let toastTimer;

      const isValid = () => inputs.name.value.trim().length > 0 && parsePrice(inputs.price.value) > 0;
      const renderArt = () => {
        $("#adArt").innerHTML = adArtSvg(state.art);
        $("#adLeaves").innerHTML = adLeavesSvg(state.art);
        ad.dataset.art = state.art;
      };

      function setSlider(n) {
        const max = Math.max(1500, Math.ceil((n * 1.15) / 100) * 100);
        inputs.slider.max = String(max);
        inputs.slider.value = String(Math.min(n, max));
        inputs.slider.style.setProperty("--p", ((Math.min(n, max) / max) * 100).toFixed(1) + "%");
      }
      function setAdPrice(n, from) {
        if (from !== "field") inputs.adprice.value = String(n);
        if (from !== "badge") els.price.textContent = "৳" + fmt(n);
        if (from !== "slider") setSlider(n);
        else
          inputs.slider.style.setProperty(
            "--p",
            ((Number(inputs.slider.value) / Number(inputs.slider.max)) * 100).toFixed(1) + "%",
          );
      }
      function syncAd() {
        els.name.textContent = inputs.name.value.trim();
        els.feature.textContent = inputs.feature.value.trim();
        const p = parsePrice(inputs.adprice.value);
        els.price.textContent = p > 0 ? "৳" + fmt(p) : "৳—";
        if (p > 0) setSlider(p);
      }
      function setText(key, value) {
        els[key].textContent = value;
        if (key === "name") inputs.name.value = value;
        if (key === "feature") inputs.feature.value = value;
      }
      const afterFix = () => {
        state.checked = false;
        state.approved = false;
        refresh();
      };
      function removeText(key, w) {
        setText(
          key,
          els[key].textContent
            .replace(w, "")
            .replace(/\s{2,}/g, " ")
            .replace(/\s([.,!?])/g, "$1")
            .trim(),
        );
        afterFix();
      }
      function replaceWord(key, w, s) {
        const fixed = /^[A-Z]/.test(w) ? s[0].toUpperCase() + s.slice(1) : s;
        setText(key, els[key].textContent.replace(new RegExp("\\b" + w + "\\b"), fixed));
        afterFix();
      }

      function runChecks() {
        const items = [];
        if (!inputs.name.value.trim()) items.push({ level: "err", msg: t("c.name.none") });
        const formP = parsePrice(inputs.price.value);
        const adP = parsePrice(els.price.textContent);
        const useForm = {
          label: t("c.price.fix", { form: fmt(formP || 0) }),
          run: () => {
            setAdPrice(formP);
            afterFix();
          },
        };
        if (!(formP > 0)) items.push({ level: "err", msg: t("c.price.none") });
        else if (!(adP > 0)) items.push({ level: "err", msg: t("c.price.adbad"), fix: useForm });
        else if (adP !== formP)
          items.push({ level: "err", msg: t("c.price.bad", { ad: fmt(adP), form: fmt(formP) }), fix: useForm });
        else items.push({ level: "ok", msg: t("c.price.ok") });

        const claimItems = [];
        for (const key of ["name", "feature"]) {
          for (const re of CLAIMS) {
            const m = re.exec(els[key].textContent);
            if (m) {
              const w = m[0];
              claimItems.push({
                level: "warn",
                msg: t("c.claims.bad", { w }),
                fix: { label: t("c.claims.fix"), run: () => removeText(key, w) },
              });
            }
          }
        }
        items.push(...(claimItems.length ? claimItems : [{ level: "ok", msg: t("c.claims.ok") }]));

        const spellItems = [];
        for (const key of ["name", "feature"]) {
          for (const m of els[key].textContent.matchAll(/[A-Za-z]+/g)) {
            const w = m[0];
            const sug = Object.prototype.hasOwnProperty.call(MISSPELL, w.toLowerCase())
              ? MISSPELL[w.toLowerCase()]
              : null;
            if (sug)
              spellItems.push({
                level: "err",
                msg: t("c.spell.bad", { w, s: sug }),
                fix: { label: t("c.spell.fix"), run: () => replaceWord(key, w, sug) },
              });
          }
        }
        items.push(...(spellItems.length ? spellItems : [{ level: "ok", msg: t("c.spell.ok") }]));
        return { items, issues: items.filter((i) => i.level !== "ok") };
      }

      function renderChecks(res) {
        ui.list.innerHTML = "";
        for (const it of res.items) {
          const li = document.createElement("li");
          li.className = "check";
          li.dataset.level = it.level;
          li.innerHTML = `<svg class="ck" aria-hidden="true"><use href="#${it.level === "ok" ? "i-checkc" : "i-flag"}"/></svg><span class="ck-msg"></span>`;
          li.querySelector(".ck-msg").textContent = it.msg;
          if (it.fix) {
            const b = document.createElement("button");
            b.type = "button";
            b.className = "fix";
            b.textContent = it.fix.label;
            b.addEventListener("click", it.fix.run);
            li.append(b);
          }
          ui.list.append(li);
        }
      }

      function refresh() {
        const res = runChecks();
        const valid = isValid();
        const issues = res.issues;
        renderChecks(res);

        const level = state.approved
          ? "ok"
          : issues.some((i) => i.level === "err")
            ? "err"
            : issues.length
              ? "warn"
              : "ok";
        ui.status.dataset.level = level;
        ui.statusIcon.setAttribute("href", level === "ok" ? "#i-check" : "#i-alert");
        ui.statusMsg.textContent = state.approved
          ? t("st.approved")
          : issues.length
            ? issues.length === 1
              ? t("st.issue1")
              : t("st.issueN", { n: issues.length })
            : t("c.price.ok");

        const showList = true;
        ui.list.hidden = !showList;
        ui.detailsBtn.hidden = true;
        ui.detailsBtn.textContent = state.detailsOpen ? t("hide") : t("details");
        ui.detailsBtn.setAttribute("aria-expanded", String(showList));

        const canApprove = state.checked && valid && issues.length === 0;
        ui.approve.disabled = state.approved || !canApprove;
        ui.approve.dataset.done = state.approved ? "1" : "";
        ui.approveLabel.textContent = state.approved ? t("approvedBtn") : t("approveBtn");
        ui.approveHint.textContent = t("needCheck");
        ui.approveHint.hidden = state.checked || state.approved;
        ui.copy.hidden = !state.approved;

        const stage = !valid ? 0 : !(state.checked && issues.length === 0) ? 2 : state.approved ? 4 : 3;
        $$(".step").forEach((s, i) => {
          s.dataset.state = i < stage ? "done" : i === stage ? "current" : "idle";
        });
      }

      /* ---------------- Interactions ---------------- */
      function touch() {
        state.checked = false;
        state.approved = false;
        refresh();
      }

      inputs.name.addEventListener("input", () => {
        els.name.textContent = inputs.name.value;
        touch();
      });
      inputs.feature.addEventListener("input", () => {
        els.feature.textContent = inputs.feature.value;
        touch();
      });
      inputs.price.addEventListener("input", touch);
      inputs.adprice.addEventListener("input", () => {
        const p = parsePrice(inputs.adprice.value);
        if (p > 0) setAdPrice(p, "field");
        else els.price.textContent = "৳—";
        touch();
      });
      inputs.slider.addEventListener("input", () => {
        setAdPrice(Number(inputs.slider.value), "slider");
        touch();
      });

      for (const [key, el] of Object.entries(els)) {
        el.addEventListener("input", () => {
          if (key === "name") inputs.name.value = el.textContent;
          if (key === "feature") inputs.feature.value = el.textContent;
          if (key === "price") {
            const p = parsePrice(el.textContent);
            if (p > 0) setAdPrice(p, "badge");
          }
          touch();
        });
        el.addEventListener("keydown", (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            el.blur();
          }
        });
        el.addEventListener("paste", (e) => {
          e.preventDefault();
          const txt = ((e.clipboardData || window.clipboardData).getData("text") || "").replace(/\s+/g, " ");
          document.execCommand("insertText", false, txt);
        });
      }

      async function checkAd() {
        if (state.busy) return;
        if (!isValid()) {
          refresh();
          (inputs.name.value.trim() ? inputs.price : inputs.name).focus();
          return;
        }
        state.busy = true;
        ui.check.disabled = true;
        ui.check.setAttribute("aria-busy", "true");
        ui.checkLabel.textContent = t("f.checking");
        ui.status.classList.add("is-checking");
        await wait(reduced ? 0 : 600);
        state.checked = true;
        state.approved = false;
        state.detailsOpen = true;
        state.busy = false;
        ui.status.classList.remove("is-checking");
        ui.check.disabled = false;
        ui.check.removeAttribute("aria-busy");
        ui.checkLabel.textContent = t("f.check");
        refresh();
      }

      function loadExample(key, { check = false } = {}) {
        const ex = EXAMPLES[key];
        if (!ex) return;
        inputs.name.value = ex.name;
        inputs.price.value = String(ex.price);
        inputs.feature.value = ex.feature;
        inputs.adprice.value = String(ex.price);
        state.art = ex.art;
        state.checked = false;
        state.approved = false;
        state.detailsOpen = false;
        renderArt();
        syncAd();
        refresh();
        if (check) void checkAd();
      }

      $("#adForm").addEventListener("submit", (e) => {
        e.preventDefault();
        void checkAd();
      });
      ui.approve.addEventListener("click", () => {
        if (!ui.approve.disabled) {
          state.approved = true;
          refresh();
        }
      });
      ui.detailsBtn.addEventListener("click", () => {
        state.detailsOpen = !state.detailsOpen;
        refresh();
      });

      const adText = () =>
        [els.name.textContent.trim(), els.feature.textContent.trim(), els.price.textContent.trim()].join("\n");
      function legacyCopy(text) {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.cssText = "position:fixed;opacity:0;top:0;left:0";
        document.body.append(ta);
        ta.select();
        let ok = false;
        try {
          ok = document.execCommand("copy");
        } catch (e) {
          ok = false;
        }
        ta.remove();
        return ok;
      }
      ui.copy.addEventListener("click", async () => {
        const text = adText();
        try {
          await navigator.clipboard.writeText(text);
          toast(t("copied"));
        } catch (e) {
          toast(legacyCopy(text) ? t("copied") : t("copyFail"));
        }
      });

      function toast(msg) {
        const el = $("#toast");
        el.textContent = msg;
        el.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
      }
      const scrollToEl = (el, block = "start") => el.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block });
      const goStage = (focusEl) => {
        scrollToEl($("#stage"));
        if (focusEl) setTimeout(() => focusEl.focus({ preventScroll: true }), reduced ? 0 : 450);
      };

      $$(".step").forEach((btn) =>
        btn.addEventListener("click", () => {
          const n = Number(btn.dataset.step);
          scrollToEl($("#stage"));
          setTimeout(
            () => {
              if (n === 1) inputs.name.focus({ preventScroll: true });
              else if (n === 2) els.name.focus({ preventScroll: true });
              else if (n === 3) ui.check.focus({ preventScroll: true });
              else ui.approve.focus({ preventScroll: true });
            },
            reduced ? 0 : 450,
          );
        }),
      );

      async function tour() {
        if (touring) return;
        touring = true;
        scrollToEl($("#how"), "center");
        await wait(reduced ? 100 : 500);
        for (const s of $$(".step")) {
          s.classList.add("is-tour");
          await wait(850);
          s.classList.remove("is-tour");
        }
        touring = false;
      }
      $("#seeHow").addEventListener("click", tour);
      $("#trySample").addEventListener("click", () => {
        if (!window.AdBanaoAuth) {
          location.hash = "#signin";
          return;
        }
        AdBanaoAuth.me()
          .then(() => {
            location.href = "/next/create";
          })
          .catch(() => {
            location.hash = "#signin";
          });
      });
      $("#learnBtn").addEventListener("click", () => scrollToEl($("#faq")));

      /* Features: staircase cards with small live previews */
      (function () {
        const st = $(".fstack");
        if (!st) return;
        const cards = [...st.querySelectorAll(".fc")];
        const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
        let ptype = "mouse";
        const later = (c, fn, ms) => {
          (c._t = c._t || []).push(setTimeout(fn, ms));
        };
        const clear = (c) => {
          (c._t || []).forEach(clearTimeout);
          c._t = [];
        };
        const restart = (c, cls) => {
          c.classList.remove(cls);
          void c.offsetWidth;
          c.classList.add(cls);
        };

        /* per-card previews */
        const val = (c) => c.querySelector(".ed-v");
        const demo = {
          1: { play: (c) => restart(c, "play"), reset: (c) => c.classList.remove("play") },
          2: {
            play(c) {
              const v0 = t("fd2.v0"),
                v1 = t("fd2.v1");
              let p = 0;
              while (p < v0.length && p < v1.length && v0[p] === v1[p]) p++;
              const frames = [];
              for (let k = v0.length; k >= p; k--) frames.push(v0.slice(0, k));
              for (let k = p + 1; k <= v1.length; k++) frames.push(v1.slice(0, k));
              c.dataset.s = "0";
              if (reduced) {
                val(c).textContent = v1;
                c.dataset.s = "2";
                return;
              }
              c.dataset.typing = "1";
              frames.forEach((f, i) =>
                later(
                  c,
                  () => {
                    val(c).textContent = f;
                  },
                  260 + i * 80,
                ),
              );
              const end = 260 + frames.length * 80;
              later(
                c,
                () => {
                  delete c.dataset.typing;
                  c.dataset.s = "1";
                },
                end + 80,
              );
              later(
                c,
                () => {
                  c.dataset.s = "2";
                },
                end + 900,
              );
            },
            reset(c) {
              delete c.dataset.typing;
              c.dataset.s = "0";
              val(c).textContent = t("fd2.v0");
            },
          },
          3: {
            play(c) {
              c.classList.remove("run", "done");
              if (reduced) {
                c.classList.add("run", "done");
                return;
              }
              later(c, () => c.classList.add("run"), 60);
              later(c, () => c.classList.add("done"), 1250);
            },
            reset(c) {
              c.classList.remove("run", "done");
            },
          },
          4: {
            play(c) {
              if (c.dataset.manual) return;
              later(c, () => setLg(c, "bn"), reduced ? 0 : 350);
            },
            reset(c) {
              delete c.dataset.manual;
              setLg(c, "en");
            },
          },
        };
        const setLg = (c, l) => {
          c.dataset.lg = l;
          c.querySelectorAll(".fsw").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.d === l)));
        };

        const run = (c) => {
          clear(c);
          demo[c.dataset.k].reset(c);
          demo[c.dataset.k].play(c);
        };
        const activate = (c) => {
          if (c.classList.contains("act")) return;
          c.classList.add("act");
          run(c);
        };
        const deactivate = (c) => {
          if (!c.classList.contains("act") && !c._t?.length) return;
          c.classList.remove("act");
          clear(c);
          demo[c.dataset.k].reset(c);
        };

        cards.forEach((c, i) => {
          c.style.setProperty("--i", i);
          c.addEventListener("pointerdown", (e) => {
            ptype = e.pointerType || "mouse";
          });
          c.addEventListener("pointerenter", (e) => {
            if (e.pointerType === "mouse") activate(c);
          });
          c.addEventListener("pointerleave", (e) => {
            if (e.pointerType === "mouse") deactivate(c);
          });
          c.addEventListener("focus", () => {
            if (c.matches(":focus-visible")) activate(c);
          });
          c.addEventListener("blur", () => deactivate(c));
          c.addEventListener("click", () => {
            if (ptype === "mouse") return;
            const was = c.classList.contains("act");
            cards.forEach(deactivate);
            if (!was) activate(c);
          });
          /* badge: replay the preview (or flip the language) */
          const tag = c.querySelector(".ftag");
          if (tag)
            tag.addEventListener("click", (e) => {
              e.stopPropagation();
              c.classList.add("act");
              run(c);
            });
        });

        /* export format chips */
        st.querySelectorAll(".chip").forEach((b) =>
          b.addEventListener("click", (e) => {
            e.stopPropagation();
            b.parentNode.querySelectorAll(".chip").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
            const c = b.closest(".fc");
            c.classList.add("act");
            run(c);
          }),
        );
        /* demo language switch */
        st.querySelectorAll(".fsw").forEach((b) =>
          b.addEventListener("click", (e) => {
            e.stopPropagation();
            const c = b.closest(".fc");
            clear(c);
            c.dataset.manual = "1";
            setLg(c, b.dataset.d);
          }),
        );

        document.addEventListener("click", (e) => {
          if (ptype !== "mouse" && !e.target.closest(".fc")) cards.forEach(deactivate);
        });
        /* keep previews in step with the site language */
        new MutationObserver(() =>
          cards.forEach((c) => {
            const on = c.classList.contains("act");
            clear(c);
            demo[c.dataset.k].reset(c);
            if (on) demo[c.dataset.k].play(c);
          }),
        ).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
        demo[2].reset(cards[1]);

        if (!("IntersectionObserver" in window) || reduced) return;
        st.classList.add("pre");
        const io = new IntersectionObserver(
          (es) => {
            if (es.some((e) => e.isIntersecting)) {
              st.classList.remove("pre");
              st.classList.add("in");
              io.disconnect();
            }
          },
          { threshold: 0.25 },
        );
        io.observe(st);
      })();

      /* One horizontal 360° flip of the ad card on the first scroll */
      (function () {
        let flipped = false,
          io = null;
        const flip = () => {
          if (flipped) return;
          const r = $(".win").getBoundingClientRect();
          if (r.bottom < 0 || r.top > innerHeight) return;
          flipped = true;
          ["scroll", "wheel", "touchmove", "keydown"].forEach((ev) => window.removeEventListener(ev, flip, true));
          if (io) io.disconnect();
          if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
          const win = $(".win");
          const wide = matchMedia("(min-width: 960px)").matches;
          const y0 = wide ? -9 : 0;
          const tf = (y) => `perspective(1600px) rotateY(${y}deg)` + (wide ? " rotateX(3deg) rotateZ(1.2deg)" : "");
          win.animate([{ transform: tf(y0) }, { transform: tf(y0 + 360) }], { duration: 1400, easing: "ease-in-out" });
        };
        ["scroll", "wheel", "touchmove", "keydown"].forEach((ev) =>
          window.addEventListener(ev, flip, { passive: true, capture: true }),
        );
        if ("IntersectionObserver" in window) {
          let first = true;
          io = new IntersectionObserver(
            () => {
              if (first) {
                first = false;
                return;
              }
              flip();
            },
            { threshold: [0.2, 0.5, 0.8] },
          );
          io.observe($(".win"));
        }
        setTimeout(flip, 500);
      })();

      /* Header */
      const menuBtn = $("#menuBtn");
      const mobileNav = $("#mobileNav");
      function setMenu(open) {
        mobileNav.hidden = !open;
        menuBtn.setAttribute("aria-expanded", String(open));
        menuBtn.querySelector("use").setAttribute("href", open ? "#i-close" : "#i-menu");
      }
      menuBtn.addEventListener("click", () => setMenu(mobileNav.hidden));
      mobileNav.addEventListener("click", (e) => {
        if (e.target.closest("a")) setMenu(false);
      });
      document.addEventListener("click", (e) => {
        const b = e.target.closest("[data-act]");
        if (!b) return;
        setMenu(false);
        if (b.dataset.act === "start") location.hash = "#signup";
        else if (b.dataset.act === "signin") location.hash = "#signin";
      });

      function applyLang() {
        document.documentElement.lang = lang;
        $$("[data-i18n]").forEach((e) => {
          e.textContent = t(e.dataset.i18n);
        });
        $$("[data-i18n-html]").forEach((e) => {
          e.innerHTML = t(e.dataset.i18nHtml);
        });
        $$("[data-i18n-aria]").forEach((e) => e.setAttribute("aria-label", t(e.dataset.i18nAria)));
        $$("[data-l]").forEach((s) => s.classList.toggle("on", s.dataset.l === lang));
        $$(".ex .lab").forEach((e) => {
          e.textContent = t(e.dataset.k);
        });
        if (state.busy) ui.checkLabel.textContent = t("f.checking");
        refresh();
      }
      $("#langBtn").addEventListener("click", () => {
        lang = lang === "en" ? "bn" : "en";
        store.set("adbanao-lang", lang);
        applyLang();
      });

      const root = document.documentElement;
      const themeBtn = $("#themeBtn");
      const effectiveTheme = () => root.dataset.theme || "light";
      const syncThemeBtn = () => {
        themeBtn.dataset.mode = effectiveTheme();
      };
      const savedTheme = store.get("adbanao-theme");
      root.dataset.theme = savedTheme === "dark" ? "dark" : "light";
      themeBtn.addEventListener("click", () => {
        const next = effectiveTheme() === "dark" ? "light" : "dark";
        root.dataset.theme = next;
        store.set("adbanao-theme", next);
        syncThemeBtn();
      });
      matchMedia("(prefers-color-scheme: dark)").addEventListener("change", syncThemeBtn);

      /* Example cards */

      const shot = (k) => PHOTOS[EXAMPLES[k].art];
      const bnDig = (v) => String(v).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
      const loc = (v) => (lang === "bn" ? bnDig(v) : String(v));
      const pad2 = (n) => loc(String(n).padStart(2, "0"));
      const esc = (x) => String(x).replace(/&/g, "&amp;").replace(/</g, "&lt;");

      /* Editorial showcase: one featured visual, three supporting ones */
      function buildExamples() {
        const root = $("#exShow");
        if (!root) return;
        const frame = $("#shFrame"),
          imgs = [...frame.querySelectorAll("img")],
          chip = $(".sh-cur", frame);
        const title = $("#shTitle"),
          desc = $("#shDesc"),
          plate = $("#shPlate");
        const idx = $("#shIdx"),
          others = $("#shOthers");
        let sel = 0;

        ORDER.forEach((k, i) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "sh-n";
          b.dataset.i = i;
          idx.append(b);
        });
        for (let s = 0; s < 3; s++) {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "sh-th";
          b.style.setProperty("--k", s);
          b.innerHTML = '<span class="sh-ph"><img alt=""></span><span class="sh-cap"><i></i><b></b></span>';
          others.append(b);
        }
        const thumbs = [...others.children],
          dots = [...idx.children];

        function swapImage() {
          const key = ORDER[sel];
          const front = imgs.find((m) => m.classList.contains("cur")),
            back = imgs.find((m) => m !== front);
          back.src = shot(key);
          back.style.setProperty("--op", OPOS[EXAMPLES[key].art]);
          back.classList.remove("enter");
          void back.offsetWidth;
          front.classList.remove("cur");
          back.classList.add("cur");
          if (!reduced) back.classList.add("enter");
        }

        function paint(animate) {
          const key = ORDER[sel],
            ex = EXAMPLES[key],
            label = t("ex." + key);
          title.innerHTML =
            '<span class="in' +
            (animate ? "" : " st") +
            '">' +
            esc(label).replace(/\s(&amp;|ও)\s/, " <em>$1</em> ") +
            "</span>";
          desc.textContent = t("ex.d." + key);
          if (animate) {
            desc.style.animation = "none";
            void desc.offsetWidth;
            desc.style.animation = "";
          }
          plate.classList.toggle("st", !animate);
          plate.innerHTML =
            '<span class="sh-pn">' +
            pad2(sel + 1) +
            '</span><span class="sh-pt"><small>' +
            esc(t("ex.sample")) +
            "</small><b>" +
            esc(ex.name) +
            "</b><span>" +
            esc(ex.feature) +
            " · ৳" +
            loc(fmt(ex.price)) +
            "</span></span>";
          $("#shNum").textContent = pad2(sel + 1);
          $("#shTot").textContent = pad2(ORDER.length);
          $("#shBar").style.transform = "scaleX(" + (sel + 1) / ORDER.length + ")";
          frame.setAttribute("aria-label", t("ex.try") + ": " + label);
          dots.forEach((d, i) => {
            d.textContent = pad2(i + 1);
            d.setAttribute("aria-pressed", String(i === sel));
            d.setAttribute("aria-label", t("ex." + ORDER[i]));
          });
          const rest = ORDER.map((_, i) => i).filter((i) => i !== sel);
          thumbs.forEach((b, s) => {
            const i = rest[s],
              k = ORDER[i],
              im = $("img", b);
            b.dataset.i = i;
            im.src = shot(k);
            im.style.setProperty("--op", OPOS[EXAMPLES[k].art]);
            $(".sh-ph", b).style.setProperty("--op", OPOS[EXAMPLES[k].art]);
            $("i", b).textContent = pad2(i + 1);
            $("b", b).textContent = t("ex." + k);
            b.setAttribute("aria-label", t("ex." + k));
            if (animate && !reduced) {
              b.classList.remove("sw");
              void b.offsetWidth;
              b.classList.add("sw");
            }
          });
          if (animate) swapImage();
        }

        const select = (i) => {
          if (i === sel) return;
          sel = i;
          paint(true);
        };
        const go = () => {
          loadExample(ORDER[sel], { check: true });
          scrollToEl($("#stage"));
        };
        frame.addEventListener("click", go);
        $("#shTry").addEventListener("click", go);
        thumbs.forEach((b) => b.addEventListener("click", () => select(+b.dataset.i)));
        dots.forEach((d, i) => d.addEventListener("click", () => select(i)));
        idx.addEventListener("keydown", (e) => {
          const d =
            e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
          if (!d) return;
          e.preventDefault();
          const n = (sel + d + ORDER.length) % ORDER.length;
          select(n);
          dots[n].focus();
        });

        /* pointer-following "Try it" chip (mouse only) */
        if (matchMedia("(hover: hover) and (pointer: fine)").matches) {
          const mv = (e) => {
            const r = frame.getBoundingClientRect();
            chip.style.transform =
              "translate3d(" + (e.clientX - r.left) + "px," + (e.clientY - r.top) + "px,0) translate(-50%,-50%)";
          };
          frame.addEventListener("pointerenter", mv);
          frame.addEventListener("pointermove", mv);
        }

        imgs[0].src = shot(ORDER[0]);
        imgs[0].style.setProperty("--op", OPOS[EXAMPLES[ORDER[0]].art]);
        paint(false);
        new MutationObserver(() => paint(false)).observe(document.documentElement, {
          attributes: true,
          attributeFilter: ["lang"],
        });

        if ("IntersectionObserver" in window && !reduced) {
          root.classList.add("pre");
          [...root.querySelectorAll(".sh-info > *")].forEach((el, i) => el.style.setProperty("--i", i));
          const io = new IntersectionObserver(
            (es) => {
              if (es.some((e) => e.isIntersecting)) {
                root.classList.remove("pre");
                root.classList.add("in");
                io.disconnect();
              }
            },
            { threshold: 0.15 },
          );
          io.observe(root);
        }
      }

      /* Closing band: shield draws in, gentle pointer parallax */
      function initAssure() {
        const band = $(".assure");
        if (!band) return;
        const art = $(".assure-art", band),
          btn = $("#learnBtn");
        if (!reduced && matchMedia("(hover: hover) and (pointer: fine)").matches) {
          band.addEventListener("pointermove", (e) => {
            const r = band.getBoundingClientRect();
            band.style.setProperty("--px", (((e.clientX - r.left) / r.width - 0.5) * 2).toFixed(3));
            band.style.setProperty("--py", (((e.clientY - r.top) / r.height - 0.5) * 2).toFixed(3));
          });
          band.addEventListener("pointerleave", () => {
            band.style.setProperty("--px", 0);
            band.style.setProperty("--py", 0);
          });
        }
        const redraw = () => {
          if (reduced) return;
          art.classList.remove("redraw");
          void art.getBoundingClientRect();
          art.classList.add("redraw");
        };
        btn.addEventListener("pointerenter", redraw);
        btn.addEventListener("focus", redraw);
        if ("IntersectionObserver" in window && !reduced) {
          band.classList.add("pre");
          const io = new IntersectionObserver(
            (es) => {
              if (es.some((e) => e.isIntersecting)) {
                band.classList.remove("pre");
                band.classList.add("in");
                io.disconnect();
              }
            },
            { threshold: 0.25 },
          );
          io.observe(band);
        }
      }

      /* Boot */
      renderArt();
      syncAd();
      buildExamples();
      initAssure();
      syncThemeBtn();
      applyLang();
    })();
  }
  {
    (function () {
      var ov = document.getElementById("authView"),
        fr = document.getElementById("authFrame"),
        hdr = document.querySelector("header"),
        loaded = false,
        pending = null;
      function theme() {
        return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      }
      function lang() {
        return document.documentElement.lang === "bn" ? "bn" : "en";
      }
      function sizeFrame() {
        ov.style.setProperty("--hdrH", (hdr ? hdr.offsetHeight : 70) + "px");
      }
      function send(mode) {
        var d = { type: "ab-open", mode: mode, theme: theme(), lang: lang() };
        if (loaded && fr.contentWindow) fr.contentWindow.postMessage(d, location.origin);
        else pending = d;
      }
      function load() {
        if (fr.getAttribute("data-ready")) return;
        fr.setAttribute("data-ready", "1");
        fr.addEventListener("load", function () {
          loaded = true;
          if (pending && fr.contentWindow) {
            fr.contentWindow.postMessage(pending, location.origin);
            pending = null;
          }
        });
        fr.srcdoc = document.getElementById("authSrc").textContent.replace(/<\\\/script/g, "</script");
      }
      function page(on) {
        ["main", "footer"].forEach(function (t) {
          var e = document.querySelector(t);
          if (e) e.style.display = on ? "none" : "";
        });
      }
      function show(mode) {
        load();
        sizeFrame();
        ov.hidden = false;
        page(true);
        window.scrollTo(0, 0);
        send(mode);
      }
      function hide() {
        if (ov.hidden) return false;
        ov.hidden = true;
        page(false);
        return true;
      }
      function route() {
        var h = location.hash;
        if (h === "#signin") show("in");
        else if (h === "#signup") show("up");
        else if (hide() && h.length > 1) {
          var el = document.getElementById(h.slice(1));
          if (el)
            setTimeout(function () {
              el.scrollIntoView();
            }, 0);
        }
      }
      function goHome(then) {
        if (location.hash === "#signin" || location.hash === "#signup") {
          location.hash = "#top";
        }
        hide();
        if (then === "start") {
          var b = document.getElementById("trySample");
          if (b)
            setTimeout(function () {
              b.click();
            }, 60);
        }
      }
      addEventListener("hashchange", route);
      addEventListener("resize", function () {
        if (!ov.hidden) sizeFrame();
      });
      addEventListener("keydown", function (e) {
        if (e.key === "Escape" && !ov.hidden) goHome("home");
      });
      new MutationObserver(function () {
        if (!ov.hidden && loaded && fr.contentWindow)
          fr.contentWindow.postMessage({ type: "ab-sync", theme: theme(), lang: lang() }, location.origin);
      }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "lang"] });
      addEventListener("message", function (e) {
        if (e.source !== fr.contentWindow) return;
        var d = e.data || {};
        if (d.type === "ab-go") goHome(d.to);
        else if (d.type === "ab-mode") {
          try {
            history.replaceState(null, "", d.mode === "up" ? "#signup" : "#signin");
          } catch (_) {}
        }
      });
      route();
    })();
  }
  {
    /* Signed-in state for the home page header: circular avatar badge with a menu. */
    (function () {
      var L = {
        en: { dash: "Dashboard", profile: "Profile", out: "Sign out", admin: "Admin", acct: "Account menu" },
        bn: { dash: "ড্যাশবোর্ড", profile: "প্রোফাইল", out: "সাইন আউট", admin: "অ্যাডমিন", acct: "অ্যাকাউন্ট মেনু" },
      };
      function lang() {
        return document.documentElement.lang === "bn" ? "bn" : "en";
      }
      function $(id) {
        return document.getElementById(id);
      }
      var user = null;
      function initial(u) {
        var n = (u.display_name || u.email || "?").trim();
        return (Array.from(n)[0] || "?").toUpperCase();
      }
      function mobile(on) {
        document.querySelectorAll("#mobileNav .no-sm").forEach(function (e) {
          e.hidden = on;
        });
        var old = $("mobAcct");
        if (old) old.remove();
        if (!on) return;
        var box = document.createElement("div");
        box.id = "mobAcct";
        box.innerHTML =
          '<a href="/next/dashboard" class="no-sm" data-d></a><a href="/next/profile" data-p></a><a href="/next/admin" data-a hidden></a><button type="button" data-o></button>';
        $("mobileNav").appendChild(box);
        box.style.display = "contents";
        box.querySelector("[data-o]").onclick = signout;
      }
      function paint() {
        if (!user) return;
        var t = L[lang()];
        $("avatarBtn").setAttribute("aria-label", t.acct + ": " + user.email);
        $("avDash").textContent = t.dash;
        $("avProfile").textContent = t.profile;
        $("avOut").textContent = t.out;
        $("avAdmin").textContent = t.admin;
        var m = $("mobAcct");
        if (m) {
          m.querySelector("[data-d]").textContent = t.dash;
          m.querySelector("[data-p]").textContent = t.profile + " (" + user.display_name + ")";
          m.querySelector("[data-o]").textContent = t.out;
          m.querySelector("[data-a]").textContent = t.admin;
        }
      }
      function setIn(u) {
        user = u;
        $("avatarBtn").textContent = initial(u);
        showNavAvatar($("avatarBtn"), u);
        $("avatarBtn").title = u.display_name + " (" + u.email + ")";
        $("avName").textContent = u.display_name;
        $("avEmail").textContent = u.email;
        var admin = u.role === "admin";
        $("avAdmin").hidden = !admin;
        $("avatarWrap").classList.add("on");
        $("dashBtn").classList.add("on");
        document.querySelectorAll("header .only-sm").forEach(function (e) {
          e.hidden = true;
          e.style.display = "none";
        });
        mobile(true);
        var m = $("mobAcct");
        if (m) m.querySelector("[data-a]").hidden = !admin;
        paint();
        // Leave the sign-in screen and show the home page with the badge visible.
        if (location.hash === "#signin" || location.hash === "#signup") {
          location.hash = "#top";
        }
      }
      function setOut() {
        user = null;
        $("avatarWrap").classList.remove("on");
        $("dashBtn").classList.remove("on");
        document.querySelectorAll("header .only-sm").forEach(function (e) {
          e.hidden = false;
          e.style.display = "";
        });
        mobile(false);
      }
      function signout() {
        AdBanaoAuth.logout()
          .catch(function () {})
          .then(function () {
            setOut();
            location.href = "/next/";
          });
      }
      function refresh() {
        if (window.AdBanaoAuth) return AdBanaoAuth.me().then(setIn, setOut);
      }
      $("avatarBtn").addEventListener("click", function (e) {
        e.stopPropagation();
        var m = $("avatarMenu");
        m.hidden = !m.hidden;
        this.setAttribute("aria-expanded", String(!m.hidden));
      });
      document.addEventListener("click", function (e) {
        if (!e.target.closest("#avatarWrap")) {
          $("avatarMenu").hidden = true;
          $("avatarBtn").setAttribute("aria-expanded", "false");
        }
      });
      document.addEventListener("keydown", function (e) {
        if (e.key === "Escape") $("avatarMenu").hidden = true;
      });
      $("avOut").addEventListener("click", signout);
      addEventListener("message", function (e) {
        var f = $("authFrame");
        if (f && e.source === f.contentWindow && e.data && e.data.type === "ab-authed") {
          refresh();
        }
      });
      new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
      refresh();
    })();
  }
}
