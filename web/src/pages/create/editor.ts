/* What the create page does: the draft on the server, the pieces on the ad, undo, checks, approval and download, the
background remover, the logo and the post text. The page (Create.tsx) draws from `s` and calls these; every change
ends with `paint()`, which redraws the page. Kept outside React state on purpose: saves, checks and downloads overlap in
time, and each must see the latest values, as the old page's script did. */

import { flushSync } from "react-dom";

import { cutoutEnabled, cutoutSupported, removeBackground } from "@/legacy/pages/cutout";
import {
  approvalState,
  createAdsApi,
  errorText,
  errorWithRequestId,
  type Ad,
  type Verification,
} from "@/legacy/pages/adsApi";
import { prepareForUpload } from "@/legacy/pages/photoPrep";
import { createPreviewer, drawPreview, type PreviewChange, type RenderSpec } from "@/features/editor";
import { buildPost, PLATFORMS, type PlatformId } from "@/legacy/pages/postText";
import {
  buildLayout,
  computeChecks,
  digits,
  isExtra,
  loadLayout,
  MAX_UNDO,
  startPieces,
  stripClaims,
  SYM,
  type Lang,
  type Phase,
  type Pieces,
  type Size,
  type Texts,
} from "./model";

export type FormField = "pname" | "price" | "cur" | "orig" | "unit" | "brand";
export interface AiInfo {
  available: boolean;
  daily_limit: number;
  moods: Array<{ key: string; label: string }>;
}
interface Drag {
  k: string;
  c?: string | null;
  pc?: string;
  sx: number;
  sy: number;
  ox?: number;
  oy?: number;
  ow?: number | null;
  ofs?: number;
  wpx?: number;
  hpx?: number;
  o?: { x: number; y: number; w: number; h: number };
  r: DOMRect;
  moved: boolean;
}
interface Pan {
  sx: number;
  sy: number;
  fx: number;
  fy: number;
  ex: number;
  ey: number;
  moved: boolean;
}

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T | null;

export function makeEditor(paint: () => void, spec: RenderSpec) {
  const api = createAdsApi(); // the server: brand, product, photo and ad

  const s = {
    lang: "en" as Lang,
    size: "fb" as Size,
    tpl: 0,
    sel: null as string | null,
    phase: "empty" as Phase,
    hasPhoto: false,
    photoUrl: null as string | null,
    approved: false,
    aiLimit: false,
    report: null as (Verification & { current: boolean }) | null, // the server's latest check; approval is the server's answer
    checking: false,
    approving: false,
    exporting: false,
    adId: null as number | null,
    productId: null as number | null,
    copySource: "basic",
    creating: false,
    productNote: false,
    bg: -1,
    panelOn: true,
    bgColor: null as string | null,
    bgAi: null as string | null, // the key of a background an AI painted for this ad
    aiMood: "festive",
    aiInfo: { available: false, daily_limit: 5, moods: [] } as AiInfo,
    aiBusy: false,
    photoFile: null as File | null, // the original file is never changed; a cut-out is a separate picture
    cutKept: null as string | null,
    cutPend: null as { blob: Blob; url: string } | null,
    cutBusy: false,
    cutMsg: "",
    txt: { headline: "", tagline: "", button: "", desc: "" } as Texts,
    els: startPieces(spec, "fb") as Pieces,
    hist: [] as string[],
    hi: -1,
    progress: null as string | null,
    logoFile: null as File | null, // the brand's own logo; without one no logo is drawn
    logoUrl: null as string | null,
    brandId: null as number | null,
    postPlat: "facebook" as PlatformId,
    postTexts: {} as Record<string, string>,
    postDirty: {} as Record<string, boolean>,
    postInfo: { variations: "", delivery: "", order: "" } as Record<string, string>,
    feat: [] as string[], // typed by the user; nothing is pre-filled
    claims: [] as string[],
    form: { pname: "", price: "", cur: "BDT", orig: "", unit: "", brand: "" } as Record<FormField, string>,
    brands: [] as string[],
    saveMsg: "",
    saveBad: false,
    savedPic: null as string | null,
    savedSize: "fb" as Size,
    preview: null as { url: string; size: Size } | null, // the ad with changes that are not saved yet
    toast: "",
    toastOn: false,
    typingIn: false, // true while someone types straight into a piece: redrawing then would throw the cursor away
    editGen: 0,
    regenBusy: null as string | null,
  };

  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let saveSeq = 0;
  let saving: Promise<void> | null = null;
  let prog: ReturnType<typeof setInterval> | undefined;
  let toastTimer: ReturnType<typeof setTimeout> | undefined;
  let extraN = 0;
  let drag: Drag | null = null;
  let pan: Pan | null = null;
  let lastTap: { k: string; t: number } | null = null;

  const priceStr = () => SYM[s.form.cur] + digits(s.form.price.trim(), s.lang);
  const bgKey = () => s.bgAi || (s.bg < 0 ? null : spec.backgrounds[s.bg].key);
  const clamp = (v: number, low: number, high: number) => Math.max(low, Math.min(high, v));
  const place = (v: number) => clamp(v, 0, spec.limits.max_position);
  const busy = () => !!saveTimer || s.checking || s.approving || s.exporting;
  const approval = () =>
    approvalState({ phase: s.phase, adId: s.adId, report: s.report, approved: s.approved, busy: busy() });

  function toast(m: string) {
    s.toast = m;
    s.toastOn = true;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      s.toastOn = false;
      paint();
    }, 2600);
    paint();
  }

  /* ---------- the picture: always drawn by the server, so the ad on the page is the ad in the file ---------- */
  const previewer = createPreviewer<PreviewChange>({
    read: () => (s.phase === "done" && s.adId != null ? { ad_id: s.adId, ...adLook() } : null),
    draw: drawPreview,
    show: (url, change) => {
      s.preview = { url, size: change.size as Size };
      paint();
    },
    // The saved picture takes its place: saving draws the ad too, and says so when it cannot.
    fail: () => {
      s.preview = null;
      paint();
    },
  });
  /** The picture of the ad in its present size; null while the first one in a new size is drawn. */
  function picture(): string | null {
    if (s.preview) return s.preview.size === s.size ? s.preview.url : null;
    return s.savedSize === s.size ? s.savedPic : null;
  }

  /* ---------- history ---------- */
  const snap = () =>
    JSON.stringify({
      els: s.els,
      txt: s.txt,
      size: s.size,
      tpl: s.tpl,
      bg: s.bg,
      panelOn: s.panelOn,
      bgColor: s.bgColor,
      bgAi: s.bgAi,
    });
  function commit() {
    s.hist = s.hist.slice(0, s.hi + 1);
    s.hist.push(snap());
    while (s.hist.length > MAX_UNDO + 1) s.hist.shift();
    s.hi = s.hist.length - 1;
    paint();
  }
  function restore(i: number) {
    const v = JSON.parse(s.hist[i]) as Record<string, unknown>;
    s.els = v.els as Pieces;
    s.txt = v.txt as Texts;
    s.size = v.size as Size;
    s.tpl = v.tpl as number;
    s.bg = (v.bg as number) ?? -1;
    s.panelOn = (v.panelOn as boolean) ?? true;
    s.bgColor = (v.bgColor as string) ?? null;
    s.bgAi = (v.bgAi as string) ?? null;
    s.hi = i;
    edited(true);
    paint();
  }
  /** The end of a change made in steps (a slider let go, a box left): one undo step, if anything changed. */
  function settle() {
    if (s.hist[s.hi] !== snap()) commit();
  }
  const undo = () => s.hi > 0 && restore(s.hi - 1);
  const redo = () => s.hi < s.hist.length - 1 && restore(s.hi + 1);

  /* ---------- post text (Facebook format and others), written from what the user entered ---------- */
  function postFacts() {
    return {
      headline: s.txt.headline || "",
      name: s.form.pname.trim() || "Your product",
      price: priceStr(),
      unit: s.form.unit.trim(),
      features: s.feat.slice(),
      variations: s.postInfo.variations,
      delivery: s.postInfo.delivery,
      order: s.postInfo.order,
      brand: s.form.brand.trim(),
      description: s.copySource === "basic" ? "" : s.txt.desc || "",
      lang: s.lang,
    };
  }
  function refreshPost(force = false) {
    const f = postFacts();
    PLATFORMS.forEach((p) => {
      if (force || !s.postDirty[p.id]) {
        s.postTexts[p.id] = buildPost(p.id, f);
        if (force) delete s.postDirty[p.id];
      }
    });
  }
  function buildPostSaved() {
    const texts: Record<string, string> = {};
    Object.keys(s.postDirty).forEach((k) => {
      if (s.postDirty[k] && s.postTexts[k]) texts[k] = s.postTexts[k];
    });
    const info: Record<string, string> = {};
    Object.entries(s.postInfo).forEach(([k, v]) => {
      if (v && v.trim()) info[k] = v.trim().slice(0, 300);
    });
    return { texts, info };
  }
  function loadPost(p: Ad["post"]) {
    s.postTexts = {};
    s.postDirty = {};
    s.postInfo = { variations: "", delivery: "", order: "" };
    if (p) {
      Object.assign(s.postInfo, p.info || {});
      Object.entries(p.texts || {}).forEach(([k, v]) => {
        s.postTexts[k] = v;
        s.postDirty[k] = true;
      });
    }
    refreshPost();
  }

  /* ---------- every edit ---------- */
  function edited(silent = false) {
    refreshPost();
    previewer.ask();
    scheduleSave();
    if (s.report) s.report = { ...s.report, current: false };
    if (s.approved) {
      s.approved = false;
      if (!silent) toast("Approval cancelled because you edited the ad.");
    }
    paint();
  }

  /* ---------- saving: every edit is saved to the draft after a short pause ---------- */
  function setSave(msg: string, bad = false) {
    s.saveMsg = msg || "";
    s.saveBad = bad;
    paint();
  }
  function setSavedPic(ad: Ad) {
    s.savedPic = api.imageUrl(ad.id, ad.updated_at);
    s.savedSize = ad.size as Size;
  }
  /** Show the saved picture: the ad was just drawn by something else than an edit here. */
  function dropPreview() {
    previewer.drop();
    s.preview = null;
  }
  /** The words and choices that show in the picture, as the server takes them. */
  function adLook() {
    const words = Object.entries({ headline: s.txt.headline, tagline: s.txt.tagline, cta: s.txt.button })
      .map(([k, v]) => [k, (v || "").trim()])
      .filter(([, v]) => v); // an empty box is not sent, the server keeps the old words
    return {
      size: s.size,
      template: spec.templates[s.tpl].key,
      background: bgKey(),
      layout: buildLayout(s.els, s.txt, s.panelOn, s.bgColor) as PreviewChange["layout"],
      ...(Object.fromEntries(words) as { headline?: string; tagline?: string; cta?: string }),
    };
  }
  function scheduleSave() {
    if (!s.adId || s.phase !== "done" || s.creating) return;
    if (saveTimer) clearTimeout(saveTimer);
    setSave("Saving…");
    saveTimer = setTimeout(saveNow, 900);
  }
  function saveNow() {
    saving = saveNow_();
    return saving;
  }
  async function saveNow_() {
    if (!s.adId || s.phase !== "done") return;
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = null;
    const mine = ++saveSeq;
    const description = (s.txt.desc || "").trim();
    const body: Record<string, unknown> = {
      ...adLook(),
      post: buildPostSaved(),
      ...(description ? { description } : {}),
    };
    try {
      const ad = await api.updateAd(s.adId, body);
      if (mine !== saveSeq) return;
      s.copySource = ad.copy_source;
      s.approved = !!ad.approved;
      setSavedPic(ad);
      if (saveTimer) return; // a newer edit is not stored yet: the page keeps saying "Saving…"
      setSave("Saved to your account.");
      void runChecks();
    } catch (e) {
      if (mine !== saveSeq) return;
      setSave("Not saved: " + errorText(e), true);
    }
  }
  function saveIfPending() {
    if (saveTimer) void saveNow();
  }

  /* ---------- checks on the server ---------- */
  async function runChecks() {
    if (!s.adId || s.phase !== "done") return;
    const id = s.adId;
    s.checking = true;
    paint();
    try {
      const r = await api.verifyAd(id);
      if (id !== s.adId) return;
      s.report = saveTimer ? { ...r, current: false } : r;
    } catch (e) {
      if (id === s.adId) toast("Could not check the ad: " + errorWithRequestId(e));
    } finally {
      s.checking = false;
      paint();
    }
  }
  function fixClaims() {
    s.txt = stripClaims(s.txt);
    edited();
    commit();
    toast("Claim removed.");
  }
  const localIssues = () => computeChecks(s.txt, s.claims).filter((c) => c.s === "attn");

  /* ---------- the draft on the server ---------- */
  function applyAd(ad: Ad) {
    dropPreview();
    s.adId = ad.id;
    s.productId = ad.product_id;
    s.copySource = ad.copy_source;
    s.txt = {
      headline: ad.headline ?? "",
      tagline: ad.tagline ?? "",
      button: ad.cta ?? "",
      desc: ad.description ?? "",
    };
    s.size = ad.size as Size;
    s.tpl = Math.max(
      spec.templates.findIndex((t) => t.key === ad.template),
      0,
    );
    s.bgAi = ad.background && ad.background.startsWith("ai:") ? ad.background : null;
    s.bg = spec.backgrounds.findIndex((b) => b.key === ad.background);
    s.lang = ad.language;
    document.documentElement.lang = s.lang === "bn" ? "bn" : "en";
    s.phase = "done";
    s.approved = !!ad.approved;
    s.report = null;
    s.sel = null;
    s.els = startPieces(spec, s.size);
    s.panelOn = true;
    s.bgColor = null;
    const l = loadLayout(ad.layout, s.els, s.txt);
    if (l) {
      s.panelOn = l.panelOn;
      s.bgColor = l.bgColor;
    }
    loadPost(ad.post);
    s.hist = [];
    s.hi = -1;
    setSavedPic(ad);
    setSave("Saved to your account.");
    refreshPost();
    commit();
    try {
      history.replaceState(history.state, "", location.pathname + "?ad=" + ad.id);
    } catch {
      /* the address stays as it was */
    }
  }
  function startProgress() {
    const m = ["Reading your details…", "Writing your headline…", "Writing the description…", "Running checks…"];
    let step = 0;
    clearInterval(prog);
    s.progress = m[0] + " (1 of 4)";
    prog = setInterval(() => {
      step = (step + 1) % 4;
      s.progress = m[step] + ` (${step + 1} of 4)`;
      paint();
    }, 650);
  }
  function stopProgress() {
    clearInterval(prog);
    s.progress = null;
  }
  async function createDraft() {
    if (s.creating) return;
    const name = s.form.pname.trim(),
      price = s.form.price.trim();
    if (!s.hasPhoto) {
      toast("Add a product photo first.");
      $("photo")?.focus();
      return;
    }
    if (!name) {
      toast("Enter the product name.");
      $("pname")?.focus();
      return;
    }
    if (!price) {
      toast("Enter the price.");
      $("price")?.focus();
      return;
    }
    s.creating = true;
    if (saveTimer) clearTimeout(saveTimer);
    setSave("");
    const before = s.phase;
    s.phase = "generating";
    s.approved = false;
    s.sel = null;
    startProgress();
    refreshPost();
    paint();
    try {
      const brand = await api.ensureBrand(s.form.brand.trim() || "My brand");
      const product = await api.saveProduct(brand.id, {
        name,
        price,
        currency: s.form.cur,
        unit: s.form.unit,
        original_price: s.form.orig,
        key_features: s.feat,
        allowed_claims: s.claims,
      });
      s.brandId = brand.id;
      if (s.logoFile) {
        await api.uploadLogo(brand.id, s.logoFile);
        s.logoFile = null;
      }
      // the original file (a big one is shrunk to a smaller copy first), never the cut-out
      if (s.photoFile) await api.uploadPhoto(product.id, await prepareForUpload(s.photoFile));
      const ad = await api.createAd(product.id, {
        size: s.size,
        template: spec.templates[s.tpl].key,
        background: bgKey(),
        language: s.lang,
      });
      stopProgress();
      s.productNote = false;
      applyAd(ad);
      void runChecks();
      toast(
        s.cutKept
          ? "Draft saved. The ad uses your original photo; the cut-out is not part of it yet."
          : "Draft saved to your account.",
      );
    } catch (e) {
      console.warn(e);
      s.phase = s.adId ? "done" : before === "done" ? "done" : "empty";
      setSave("Could not create the ad: " + errorText(e), true);
      toast("Could not create the ad.");
    } finally {
      s.creating = false;
      stopProgress();
      refreshPost();
      paint();
    }
  }
  /* Open a saved draft from the dashboard (?ad=ID): fill the form from the saved product and show the draft. */
  async function openDraft(id: number) {
    s.phase = "generating";
    paint();
    try {
      const ad = await api.getAd(id),
        p = await api.getProduct(ad.product_id),
        brands = await api.listBrands();
      s.form.pname = p.name;
      s.form.price = p.price == null ? "" : String(Number(p.price));
      s.form.cur = p.currency;
      s.form.orig = p.original_price == null ? "" : String(Number(p.original_price));
      s.form.unit = p.unit || "";
      const b = brands.find((x) => x.id === p.brand_id);
      s.form.brand = b?.name || "";
      s.brandId = b?.id ?? null;
      s.logoUrl = b?.logo_path ? api.logoUrl(b.id) : null;
      s.feat.splice(0, s.feat.length, ...p.key_features);
      s.claims.splice(0, s.claims.length, ...p.allowed_claims);
      s.photoUrl = api.photoUrl(p.id);
      s.hasPhoto = !!p.image_path;
      applyAd(ad);
      const saved = await api.getVerification(ad.id).catch(() => null);
      s.report = saved;
      paint();
      void runChecks(); // the product may have changed since the last check (REG-016); the saved report shows until this answers
    } catch (e) {
      s.phase = "empty";
      setSave("Could not open this ad: " + errorText(e), true);
    }
  }

  /* ---------- the signed-in person's extras ---------- */
  function loadExtras() {
    api
      .aiBackgrounds()
      .then((i) => {
        s.aiInfo = i;
        if (i.moods.length && !i.moods.some((m) => m.key === s.aiMood)) s.aiMood = i.moods[0].key;
        paint();
      })
      .catch(() => {}); // off unless the site owner set the Cloudflare keys
    api
      .listBrands()
      .then((bs) => {
        s.brands = bs.filter((b) => !b.is_archived).map((b) => b.name);
        paint();
      })
      .catch(() => {});
  }

  /* ---------- the form ---------- */
  function formInput(field: FormField, value: string) {
    s.form[field] = value;
    if (s.adId && !s.productNote) {
      s.productNote = true;
      toast("Product details are saved when you press “Create my ad” again.");
    }
    edited();
  }
  function takeFile(f: File | undefined) {
    if (!f || !f.type.startsWith("image/")) return;
    if (s.adId) toast("The new photo is used when you press “Create my ad” again.");
    dropCut();
    s.photoFile = f;
    s.photoUrl = URL.createObjectURL(f);
    s.hasPhoto = true;
    if (s.phase === "done") edited();
    paint();
  }
  function chooseLang(l: Lang) {
    if (s.adId) {
      if (l !== s.lang)
        toast("The language is chosen before the ad is written. Change it, then press “Create my ad” again.");
      return;
    }
    s.lang = l;
    document.documentElement.lang = l === "bn" ? "bn" : "en";
    refreshPost();
    paint();
  }
  /** Add a chip to the features or the allowed claims; false when the list is full. */
  function addChip(list: "feat" | "claims", text: string): boolean {
    const arr = s[list];
    if (arr.length >= 20) {
      toast("You can add up to 20.");
      return false;
    }
    arr.push(text);
    chipsChanged(list);
    return true;
  }
  function removeChip(list: "feat" | "claims", i: number) {
    s[list].splice(i, 1);
    chipsChanged(list);
  }
  function chipsChanged(list: "feat" | "claims") {
    if (list === "claims" && s.phase === "done") edited();
    else paint();
  }

  /* ---------- the logo ---------- */
  async function takeLogo(f: File | undefined) {
    if (!f || !f.type.startsWith("image/")) return;
    if (s.logoUrl && s.logoUrl.startsWith("blob:")) URL.revokeObjectURL(s.logoUrl);
    s.logoFile = f;
    s.logoUrl = URL.createObjectURL(f);
    paint();
    if (s.adId && s.phase === "done") {
      // the ad already exists: store the logo now and draw the saved picture again
      try {
        const brand = await api.ensureBrand(s.form.brand.trim() || "My brand");
        s.brandId = brand.id;
        await api.uploadLogo(brand.id, f);
        s.logoFile = null;
        await saveNow();
        dropPreview();
        setSave("Logo saved.");
      } catch (err) {
        setSave("Could not save the logo: " + errorText(err), true);
      }
    }
  }

  /* ---------- remove background (BiRefNet-lite in the browser; only when the user presses the button) ---------- */
  function dropCut() {
    if (s.cutKept) URL.revokeObjectURL(s.cutKept);
    if (s.cutPend) URL.revokeObjectURL(s.cutPend.url);
    s.cutKept = null;
    s.cutPend = null;
    s.cutBusy = false;
  }
  const cutShown = () => cutoutEnabled() && cutoutSupported() && s.hasPhoto && !!s.photoFile;
  const cutMsg = (m: string) => {
    s.cutMsg = m || "";
    paint();
  };
  async function removeBg() {
    if (!s.photoFile || s.cutBusy) return;
    s.cutBusy = true;
    cutMsg("Getting ready… the first time can take a while.");
    const file = s.photoFile;
    try {
      const blob = await removeBackground(file, cutMsg);
      if (file !== s.photoFile) return; // the user picked another photo meanwhile
      s.cutPend = { blob, url: URL.createObjectURL(blob) };
      cutMsg("Is this the product you want to keep?");
    } catch (e) {
      console.warn(e);
      cutMsg(
        "Could not remove the background on this device (" +
          String((e as Error)?.message || e).slice(0, 140) +
          "). Your photo is unchanged.",
      );
    }
    s.cutBusy = false;
    paint();
  }
  function cutKeep() {
    if (!s.cutPend) return;
    if (s.cutKept) URL.revokeObjectURL(s.cutKept);
    s.cutKept = s.cutPend.url;
    s.cutPend = null;
    s.cutMsg = "Background removed. You can undo this.";
    if (s.phase === "done") edited();
    paint();
  }
  function cutUndo() {
    if (!s.cutPend) return;
    URL.revokeObjectURL(s.cutPend.url);
    s.cutPend = null;
    cutMsg("Nothing changed.");
  }
  function cutRevert() {
    if (!s.cutKept) return;
    URL.revokeObjectURL(s.cutKept);
    s.cutKept = null;
    s.cutMsg = "Back to your original photo.";
    if (s.phase === "done") edited();
    paint();
  }

  /* ---------- pieces ---------- */
  function select(k: string | null) {
    s.sel = k;
    paint();
  }
  function toggleHidden(k: string) {
    const e = s.els[k];
    e.hidden = !e.hidden;
    if (e.hidden && s.sel === k) s.sel = null;
    edited();
    commit();
  }
  function removePiece(k: string) {
    if (!s.els[k]) return;
    if (isExtra(k)) {
      delete s.els[k];
      delete s.txt[k];
    } else s.els[k].hidden = true;
    if (s.sel === k) s.sel = null;
    edited();
    commit();
  }
  function addText() {
    if (s.phase !== "done") {
      toast("Create your ad first.");
      return;
    }
    if (Object.keys(s.els).filter(isExtra).length >= spec.limits.max_extras) {
      toast(`You can add up to ${spec.limits.max_extras} extra texts.`);
      return;
    }
    const k = "ex_" + Date.now().toString(36) + extraN++;
    s.els[k] = { x: 10, y: 88, w: 40, fs: 2.6 };
    s.txt[k] = "Your text";
    s.sel = k;
    flushSync(() => {
      edited();
      commit();
    });
    const t = $<HTMLInputElement>("tpText");
    t?.focus();
    t?.select();
  }
  /** A change from a slider or colour box while it moves (oninput): shown, saved later, not yet an undo step. */
  function tweak(f: () => void) {
    f();
    edited();
  }
  function setText(k: string, v: string) {
    s.txt[k] = v;
    edited();
  }
  function setTemplate(i: number) {
    s.tpl = i;
    Object.values(s.els).forEach((x) => delete x.color);
    edited();
    commit();
  }
  function setSize(k: Size) {
    s.size = k;
    s.els = startPieces(spec, k);
    s.sel = null;
    edited();
    commit();
  }
  function setBg(n: number) {
    if (s.phase === "empty" || s.phase === "generating") return;
    if (n === s.bg && !s.bgAi) return;
    s.bg = n;
    s.bgAi = null;
    edited();
    commit();
  }
  async function paintAiBg() {
    if (!s.adId || s.phase !== "done") return;
    s.aiBusy = true;
    paint();
    try {
      if (saveTimer) await saveNow();
      const ad = await api.makeAiBackground(s.adId, s.aiMood);
      s.bgAi = ad.background;
      s.bg = -1;
      edited(true);
      dropPreview();
      setSavedPic(ad);
      commit();
      toast("New background made by AI.");
    } catch (err) {
      toast(errorText(err));
    } finally {
      s.aiBusy = false;
      paint();
    }
  }
  async function rewrite(field: string) {
    if (!s.adId || s.regenBusy) return;
    const k = ({ headline: "headline", tagline: "tagline", button: "cta", desc: "description" } as const)[
      field as "headline"
    ];
    s.regenBusy = field;
    setSave("Asking the AI for new wording…");
    try {
      if (saveTimer) await saveNow();
      const ad = await api.rewriteText(s.adId, k);
      applyAd(ad);
      setSave("New text saved. Check it before you approve.");
    } catch (err) {
      setSave("");
      toast(errorText(err));
    } finally {
      s.regenBusy = null;
      paint();
    }
  }

  /* ---------- approve and download ---------- */
  async function approve() {
    if (!approval().canApprove || s.adId == null) return;
    s.approving = true;
    paint();
    try {
      const ad = await api.approveAd(s.adId);
      s.approved = !!ad.approved;
      toast("Ad approved. You can download it now.");
    } catch (e) {
      toast("Could not approve: " + errorWithRequestId(e));
    } finally {
      s.approving = false;
      paint();
    }
  }
  async function download() {
    if (!approval().canDownload || s.adId == null) return;
    s.exporting = true;
    paint();
    try {
      if (saveTimer) await saveNow();
      else if (saving) await saving; // the file must be the ad as it looks now
      const url = URL.createObjectURL(await api.downloadAd(s.adId)), // the server sends it only while the approval is valid
        a = document.createElement("a");
      const slug =
        (s.form.pname.trim() || "ad")
          .toLowerCase()
          .replace(/[^a-z0-9\u0980-\u09ff]+/g, "-")
          .replace(/^-|-$/g, "") || "ad";
      a.href = url;
      a.download = `${slug}-${s.size}.png`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      toast("Downloaded to your device.");
    } catch (err) {
      toast("Could not download: " + errorWithRequestId(err));
    } finally {
      s.exporting = false;
      paint();
    }
  }

  /* ---------- drag, resize, select on the ad ---------- */
  function pointerDown(e: PointerEvent, canvas: HTMLElement) {
    if (s.phase !== "done") return;
    const target = e.target as HTMLElement;
    if (target.closest("[contenteditable=true],[contenteditable=plaintext-only]")) return;
    if (s.typingIn && document.activeElement instanceof HTMLElement) document.activeElement.blur();
    const pc = target.closest<HTMLElement>("[data-pc]");
    if (pc) {
      const p = s.els.photo;
      drag = {
        k: "photo",
        pc: pc.dataset.pc,
        sx: e.clientX,
        sy: e.clientY,
        o: { x: p.x, y: p.y, w: p.w ?? 0, h: p.h ?? 0 },
        r: canvas.getBoundingClientRect(),
        moved: false,
      };
      canvas.setPointerCapture(e.pointerId);
      e.preventDefault();
      return;
    }
    const el = target.closest<HTMLElement>("[data-el]");
    if (!el) {
      const ph = target.closest<HTMLElement>("[data-photo]");
      if (ph && s.sel === "photo") {
        const im = $("thumb")?.querySelector("img"), // the same photo, whose own size the picture does not tell
          r = ph.getBoundingClientRect();
        if (im && im.naturalWidth) {
          const z = s.els.photo.zoom || 1,
            ratio = Math.max(r.width / im.naturalWidth, r.height / im.naturalHeight) * z;
          pan = {
            sx: e.clientX,
            sy: e.clientY,
            fx: s.els.photo.fx ?? 50,
            fy: s.els.photo.fy ?? 50,
            ex: im.naturalWidth * ratio - r.width,
            ey: im.naturalHeight * ratio - r.height,
            moved: false,
          };
          canvas.setPointerCapture(e.pointerId);
          e.preventDefault();
          return;
        }
      }
      select(ph ? "photo" : null);
      return;
    }
    const k = el.dataset.el!;
    s.sel = k;
    const hc = target.closest<HTMLElement>("[data-c]"),
      er = el.getBoundingClientRect(),
      E = s.els[k];
    drag = {
      k,
      c: hc ? hc.dataset.c : null,
      sx: e.clientX,
      sy: e.clientY,
      ox: E.x,
      oy: E.y,
      ow: E.w,
      ofs: E.fs,
      wpx: er.width,
      hpx: er.height,
      r: canvas.getBoundingClientRect(),
      moved: false,
    };
    canvas.setPointerCapture(e.pointerId);
    paint();
    e.preventDefault();
  }
  function pointerMove(e: PointerEvent) {
    if (pan) {
      const dx = e.clientX - pan.sx,
        dy = e.clientY - pan.sy;
      pan.moved = true;
      if (pan.ex > 1) s.els.photo.fx = Math.max(0, Math.min(100, pan.fx - (dx / pan.ex) * 100));
      if (pan.ey > 1) s.els.photo.fy = Math.max(0, Math.min(100, pan.fy - (dy / pan.ey) * 100));
      previewer.ask();
      paint();
      return;
    }
    if (!drag) return;
    const k = drag.k,
      dx = ((e.clientX - drag.sx) / drag.r.width) * 100,
      dy = ((e.clientY - drag.sy) / drag.r.height) * 100;
    drag.moved = true;
    previewer.ask();
    if (drag.pc && drag.o) {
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
      Object.assign(s.els.photo, { x, y, w, h });
      paint();
      return;
    }
    const E = s.els[k];
    if (drag.c) {
      const sgn = drag.c[1] === "r" ? 1 : -1,
        wpx = drag.wpx!,
        nw = Math.max(24, wpx + sgn * (e.clientX - drag.sx)),
        f = nw / wpx;
      E.fs = clamp(drag.ofs! * f, spec.limits.min_font_size, spec.limits.max_font_size);
      if (drag.ow) E.w = clamp(drag.ow * f, spec.limits.min_text_width, 100);
      const grow = ((nw - wpx) / drag.r.width) * 100,
        growY = ((drag.hpx! * f - drag.hpx!) / drag.r.height) * 100;
      E.x = drag.c[1] === "l" ? Math.max(0, drag.ox! - grow) : drag.ox!;
      E.y = drag.c[0] === "t" ? Math.max(0, drag.oy! - growY) : drag.oy!;
      paint();
      return;
    }
    E.x = place(drag.ox! + dx);
    E.y = place(drag.oy! + dy);
    paint();
  }
  function pointerUp() {
    if (pan) {
      const m = pan.moved;
      pan = null;
      if (m) {
        edited();
        commit();
      }
      return;
    }
    if (drag && drag.moved) {
      edited();
      commit();
    } else if (drag && !drag.c && !drag.pc && drag.k !== "photo" && s.els[drag.k]) {
      // two quick taps on a piece: type straight into it, like Canva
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
  }
  function pointerCancel() {
    pan = null;
    drag = null;
  }
  function keyDown(e: KeyboardEvent) {
    const target = e.target as HTMLElement;
    if (target.closest("[contenteditable=true],[contenteditable=plaintext-only]")) return;
    const el = target.closest<HTMLElement>("[data-el]");
    if (!el) return;
    const k = el.dataset.el!;
    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      removePiece(k);
      return;
    }
    const st = e.shiftKey ? 5 : 1,
      m = (
        { ArrowLeft: [-st, 0], ArrowRight: [st, 0], ArrowUp: [0, -st], ArrowDown: [0, st] } as Record<string, number[]>
      )[e.key];
    if (m) {
      e.preventDefault();
      s.sel = k;
      s.els[k].x = place(s.els[k].x + m[0]);
      s.els[k].y = place(s.els[k].y + m[1]);
      edited();
      commit();
    } else if ((e.key === "Enter" || e.key === " ") && s.sel !== k) {
      select(k);
    }
  }

  /* double-click a piece to type straight into it */
  function startEdit(k: string) {
    if (s.phase !== "done") return;
    flushSync(() => select(k));
    const sp = document.querySelector<HTMLElement>(`#canvas [data-ed="${k}"]`);
    if (!sp) return;
    s.typingIn = true;
    const before = k === "price" ? s.form.price : s.txt[k];
    sp.contentEditable = "plaintext-only";
    if (sp.contentEditable !== "plaintext-only") sp.contentEditable = "true";
    sp.style.cursor = "text";
    sp.style.outline = "none";
    const box = sp.parentElement as HTMLElement;
    box.style.userSelect = "text";
    sp.focus();
    const rg = document.createRange();
    rg.selectNodeContents(sp);
    const sl = getSelection();
    sl?.removeAllRanges();
    sl?.addRange(rg);
    let done = false;
    const finish = (keep: boolean) => {
      if (done) return;
      done = true;
      s.typingIn = false;
      if (!keep) {
        if (k === "price") s.form.price = before;
        else s.txt[k] = before;
      }
      sp.contentEditable = "false";
      box.style.userSelect = "";
      s.editGen++; // the typed-in text node is replaced by a fresh one
      if (keep) {
        edited();
        commit();
      } else paint();
    };
    sp.addEventListener("input", () => {
      const t = sp.textContent || "";
      if (k === "price") {
        formInput("price", t.replace(/[০-৯]/g, (d) => String("০১২৩৪৫৬৭৮৯".indexOf(d))).replace(/[^0-9.,]/g, ""));
      } else s.txt[k] = t;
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

  /* ---------- post text box ---------- */
  function setPostPlat(p: PlatformId) {
    s.postPlat = p;
    refreshPost();
    paint();
  }
  function typePost(v: string) {
    s.postTexts[s.postPlat] = v;
    s.postDirty[s.postPlat] = true;
    scheduleSave();
    paint();
  }
  function setPostInfo(k: string, v: string) {
    s.postInfo[k] = v;
    refreshPost();
    scheduleSave();
    paint();
  }
  function resetPost() {
    delete s.postDirty[s.postPlat];
    refreshPost();
    scheduleSave();
    toast("Written again from your details.");
  }
  async function copyPost(box: HTMLTextAreaElement | null) {
    try {
      await navigator.clipboard.writeText(box?.value ?? "");
      toast("Copied. Paste it into your post.");
    } catch {
      box?.select();
      toast("Press Ctrl+C to copy.");
    }
  }

  // boot: the pieces in their places and one undo step
  refreshPost();
  commit();

  return {
    s,
    api,
    priceStr,
    picture,
    dropPreview,
    approval,
    localIssues,
    cutShown,
    toast,
    undo,
    redo,
    commit,
    settle,
    edited,
    tweak,
    setText,
    select,
    toggleHidden,
    removePiece,
    addText,
    setTemplate,
    setSize,
    setBg,
    paintAiBg,
    rewrite,
    fixClaims,
    approve,
    download,
    createDraft,
    openDraft,
    loadExtras,
    formInput,
    takeFile,
    chooseLang,
    addChip,
    removeChip,
    takeLogo,
    removeBg,
    cutKeep,
    cutUndo,
    cutRevert,
    pointerDown,
    pointerMove,
    pointerUp,
    pointerCancel,
    keyDown,
    setPostPlat,
    typePost,
    setPostInfo,
    resetPost,
    copyPost,
    refreshPost,
    saveIfPending,
  };
}

export type Editor = ReturnType<typeof makeEditor>;
