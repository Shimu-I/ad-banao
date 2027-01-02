/* What the create page does: the draft on the server, the pieces on the ad, undo, checks, approval and download, the
background remover, the logo and the post text. The page (Create.tsx) draws from `s` and calls these; every change
ends with `paint()`, which redraws the page. Kept outside React state on purpose: saves, checks and downloads overlap in
time, and each must see the latest values, whatever finishes first. */

import { flushSync } from "react-dom";

import { cutoutEnabled, cutoutSupported, removeBackground } from "./cutout";
import {
  ApiError,
  approvalState,
  createAdsApi,
  errorText,
  errorWithRequestId,
  type Ad,
  type Product,
  type Verification,
} from "./adsApi";
import i18n from "@/shared/i18n";
import { prepareForUpload } from "@/shared/lib/photoPrep";
import { PHOTO_WORDS } from "@/shared/lib/photoWords";
import { pictureName, saveFile } from "@/shared/lib/saveFile";
import { drawPreview, type PreviewChange, type RenderSpec } from "./api";
import {
  buildLayout,
  computeChecks,
  isExtra,
  loadLayout,
  lookOf,
  showPrice,
  startPieces,
  stripClaims,
  templateOf,
  type Lang,
  type Phase,
  type Size,
  type Texts,
} from "./model";
import { createOnAd } from "./onAd";
import { createPreviewer } from "./preview";
import { editorReducer, newEditor, type EditorAction } from "./reducer";
import { buildPost, PLATFORMS, type PlatformId } from "@/features/ads";
export type FormField = "pname" | "price" | "cur" | "orig" | "unit" | "brand";
export interface AiInfo {
  available: boolean;
  daily_limit: number;
  moods: Array<{ key: string; label: string }>;
}
/** The pause after the last change before the draft is saved; every save is a new version of the ad. */
export const AUTOSAVE_DELAY = 1500;

const { t } = i18n;
const $ = (id: string) => document.getElementById(id);

/** What the page shows. */
const newState = (spec: RenderSpec) => ({
  lang: "en" as Lang,
  doc: newEditor(spec, "fb", spec.templates[0].key), // the ad and its undo steps; changed only by the reducer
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
  aiMood: "festive",
  aiInfo: { available: false, daily_limit: 5, moods: [] } as AiInfo,
  aiBusy: false,
  photoFile: null as File | null, // the original file is never changed; a cut-out is a separate picture
  photoStored: null as File | null, // the file that is the product's photo now; a newer one waits for the next ad
  photoNote: null as string | null, // the locale key of the remark under the photo
  photoSha: "", // names the product's photo to the server
  hasCutout: false, // the product has a photo without its background
  cutVersion: "",
  cutKept: null as { blob: Blob; url: string } | null, // for a photo that is not on the server yet
  cutPend: null as { blob: Blob; url: string } | null,
  cutBusy: false,
  cutMsg: "",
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
  saveNote: (): string => "", // asked for its words each time the page is drawn, so they follow the language
  get saveMsg() {
    return this.saveNote();
  },
  saveBad: false,
  savedPic: null as string | null,
  savedSize: "fb" as Size,
  preview: null as { url: string; size: Size } | null, // the ad with changes that are not saved yet
  toast: "",
  toastOn: false,
  typingIn: false, // true while someone types straight into a piece: redrawing then would throw the cursor away
  editGen: 0,
  regenBusy: null as string | null,
});

/** The state of the page; changed in place, and drawn again by `paint`. */
export type SessionState = ReturnType<typeof newState>;

/** The server refused the photo for a reason that the page has its own words for. */
class PhotoRefused extends Error {
  /** The locale key of those words. */
  readonly words: string;

  constructor(words: string, cause: unknown) {
    super("The photo was refused", { cause });
    this.name = "PhotoRefused";
    this.words = words;
  }
}

export function makeSession(redraw: () => void, spec: RenderSpec) {
  const api = createAdsApi(); // the server: brand, product, photo and ad

  const s = newState(spec);

  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let saveSeq = 0;
  let saving: Promise<void> | null = null;
  let prog: ReturnType<typeof setInterval> | undefined;
  let toastTimer: ReturnType<typeof setTimeout> | undefined;
  let extraN = 0;
  let onScreen = true;

  // Saves, checks and messages may end after the page is left; there is nothing to draw on then (REG-041).
  function paint() {
    if (onScreen) redraw();
  }
  const priceStr = () => showPrice(s.form.price, s.form.cur, s.lang);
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
    if (s.preview) return s.preview.size === s.doc.design.size ? s.preview.url : null;
    return s.savedSize === s.doc.design.size ? s.savedPic : null;
  }

  /* ---------- changes to the ad: all of them go through the reducer ---------- */
  /** Apply an action; true when the ad itself is different now. */
  function apply(action: EditorAction): boolean {
    const before = s.doc.design;
    s.doc = editorReducer(s.doc, action);
    return s.doc.design !== before;
  }
  /** A change by the person: shown, saved after the pause, and it cancels the approval. */
  function dispatch(action: EditorAction, silent = false) {
    if (apply(action)) edited(silent);
    else paint();
  }
  /** The end of a change made in steps (a slider let go, a box left): one undo step, if anything changed. */
  const settle = () => {
    dispatch({ type: "settle" });
  };
  const undo = () => {
    dispatch({ type: "undo" }, true);
  };
  const redo = () => {
    dispatch({ type: "redo" }, true);
  };

  /* ---------- post text (Facebook format and others), written from what the user entered ---------- */
  function postFacts() {
    return {
      headline: s.doc.design.words.headline || "",
      name: s.form.pname.trim() || t("editor.default.product", { lng: s.lang }),
      price: priceStr(),
      unit: s.form.unit.trim(),
      features: s.feat.slice(),
      variations: s.postInfo.variations,
      delivery: s.postInfo.delivery,
      order: s.postInfo.order,
      brand: s.form.brand.trim(),
      description: s.copySource === "basic" ? "" : s.doc.design.words.desc || "",
      lang: s.lang,
    };
  }
  function refreshPost(force = false) {
    const f = postFacts();
    PLATFORMS.forEach((p) => {
      if (force || !s.postDirty[p.id]) {
        s.postTexts[p.id] = buildPost(p.id, f);
        if (force) s.postDirty[p.id] = false;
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
      Object.assign(s.postInfo, p.info);
      Object.entries(p.texts).forEach(([k, v]) => {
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
      if (!silent) toast(t("editor.say.unapproved"));
    }
    paint();
  }

  /* ---------- saving: every edit is saved to the draft after a short pause ---------- */
  function setSave(note: () => string, bad = false) {
    s.saveNote = note;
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
    const { design } = s.doc;
    const words = Object.entries({
      headline: design.words.headline,
      tagline: design.words.tagline,
      cta: design.words.button,
    })
      .map(([k, v]) => [k, (v || "").trim()])
      .filter(([, v]) => v); // an empty box is not sent, the server keeps the old words
    return {
      size: design.size,
      template: design.template,
      background: design.background,
      ...(s.hasCutout ? { cutout: !!design.cutout } : {}),
      layout: buildLayout(design.pieces, design.words, design.panel, design.adColour) as PreviewChange["layout"],
      ...(Object.fromEntries(words) as { headline?: string; tagline?: string; cta?: string }),
    };
  }
  function scheduleSave() {
    if (!s.adId || s.phase !== "done" || s.creating) return;
    if (saveTimer) clearTimeout(saveTimer);
    setSave(() => t("editor.save.saving"));
    saveTimer = setTimeout(() => void saveNow(), AUTOSAVE_DELAY);
  }
  /** Whether an edit waits for its save; asked anew after every answer of the server. */
  const waiting = () => saveTimer !== null;
  function saveNow() {
    saving = saveNow_();
    return saving;
  }
  async function saveNow_() {
    if (!s.adId || s.phase !== "done") return;
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = null;
    const mine = ++saveSeq;
    const description = (s.doc.design.words.desc || "").trim();
    const body: Record<string, unknown> = {
      ...adLook(),
      post: buildPostSaved(),
      ...(description ? { description } : {}),
    };
    try {
      const ad = await api.updateAd(s.adId, body);
      if (mine !== saveSeq) return;
      s.copySource = ad.copy_source;
      s.approved = ad.approved;
      setSavedPic(ad);
      if (waiting()) return; // a newer edit is not stored yet: the page keeps saying "Saving…"
      setSave(() => t("editor.save.saved"));
      void runChecks();
    } catch (e) {
      if (mine !== saveSeq) return;
      setSave(() => t("editor.save.failed", { reason: errorText(e) }), true);
    }
  }
  function saveIfPending() {
    if (saveTimer) void saveNow();
  }

  /** The page is on screen. React may leave and enter again with the same session (StrictMode). */
  function enter() {
    onScreen = true;
  }
  /** The page is gone: the last change is still saved, but nothing is drawn any more. */
  function leave() {
    onScreen = false;
    saveIfPending();
    dropPreview();
    clearTimeout(toastTimer);
    s.toastOn = false;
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
      if (id === s.adId) toast(t("editor.say.checkFailed", { reason: errorWithRequestId(e) }));
    } finally {
      s.checking = false;
      paint();
    }
  }
  function fixClaims() {
    dispatch({ type: "words", words: stripClaims(s.doc.design.words) });
    toast(t("editor.claim.removed"));
  }
  const localIssues = () => computeChecks(s.doc.design.words, s.claims);

  /* ---------- the draft on the server ---------- */
  /** Put a saved ad in the editor, with a history of its own. */
  function openDesign(ad: Ad) {
    const size = ad.size as Size;
    const known = (key: string | null) =>
      !!key && (key.startsWith("ai:") || spec.backgrounds.some((b) => b.key === key));
    const words: Texts = {
      headline: ad.headline ?? "",
      tagline: ad.tagline ?? "",
      button: ad.cta ?? "",
      desc: ad.description ?? "",
      ...(ad.badge ? { badge: ad.badge } : {}),
      ...(ad.contact ? { contact: ad.contact } : {}),
    };
    const look = lookOf(spec, ad.design);
    const pieces = startPieces(spec, size, look);
    const layout = loadLayout(ad.layout, pieces, words); // puts the saved places and the added texts in both
    apply({
      type: "open",
      design: {
        size,
        look,
        template: templateOf(spec, ad.template).key,
        background: known(ad.background) ? ad.background : null,
        cutout: !!ad.cutout,
        adColour: layout?.bgColor ?? null,
        panel: layout?.panelOn ?? true,
        pieces,
        words,
      },
    });
  }
  function applyAd(ad: Ad) {
    dropPreview();
    s.adId = ad.id;
    s.productId = ad.product_id;
    s.copySource = ad.copy_source;
    s.lang = ad.language;
    s.phase = "done";
    s.approved = ad.approved;
    s.report = null;
    openDesign(ad);
    loadPost(ad.post);
    setSavedPic(ad);
    setSave(() => t("editor.save.saved"));
    paint();
    try {
      history.replaceState(history.state, "", `${location.pathname}?ad=${String(ad.id)}`);
    } catch {
      /* the address stays as it was */
    }
  }
  function startProgress() {
    let step = 1;
    const words = () => t("editor.progress", { what: t(`editor.progress.${String(step)}`), n: step });
    clearInterval(prog);
    s.progress = words();
    prog = setInterval(() => {
      step = (step % 4) + 1;
      s.progress = words();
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
      toast(t("editor.say.needPhoto"));
      $("photo")?.focus();
      return;
    }
    if (!name) {
      toast(t("editor.say.needName"));
      $("pname")?.focus();
      return;
    }
    if (!price) {
      toast(t("editor.say.needPrice"));
      $("price")?.focus();
      return;
    }
    s.creating = true;
    const cutBefore = photoOnAd() && cutOn();
    if (saveTimer) clearTimeout(saveTimer);
    setSave(() => "");
    s.photoNote = null;
    const before = s.phase;
    s.phase = "generating";
    s.approved = false;
    apply({ type: "select", piece: null });
    startProgress();
    refreshPost();
    paint();
    try {
      const brand = await api.ensureBrand(s.form.brand.trim() || t("editor.default.brand", { lng: s.lang }));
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
      knowPhoto(product);
      if (s.logoFile) {
        await api.uploadLogo(brand.id, s.logoFile);
        s.logoFile = null;
      }
      // the original file (a big one is shrunk to a smaller copy first); the cut-out is a picture of its own
      if (s.photoFile) await storePhoto(product.id, s.photoFile);
      const cut = s.cutKept ? await storeCut(product.id, s.cutKept.blob) : cutBefore && s.hasCutout;
      const ad = await api.createAd(product.id, {
        size: s.doc.design.size,
        template: s.doc.design.template,
        background: s.doc.design.background,
        language: s.lang,
        ...(cut ? { cutout: true } : {}),
      });
      s.photoStored = s.photoFile;
      stopProgress();
      s.productNote = false;
      applyAd(ad);
      void runChecks();
      toast(s.cutKept && !cut ? t("editor.say.draftOriginal") : t("editor.say.draft"));
      dropCut();
    } catch (e) {
      console.warn(e);
      s.phase = s.adId ? "done" : before === "done" ? "done" : "empty";
      const words = e instanceof PhotoRefused ? e.words : null;
      setSave(() => t("editor.save.createFailed", { reason: words ? t(words) : errorText(e) }), true);
      toast(t(words ?? "editor.say.createFailed"));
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
      knowPhoto(p);
      applyAd(ad);
      const saved = await api.getVerification(ad.id).catch(() => null);
      s.report = saved;
      paint();
      void runChecks(); // the product may have changed since the last check (REG-016); the saved report shows until this answers
    } catch (e) {
      s.phase = "empty";
      setSave(() => t("editor.save.openFailed", { reason: errorText(e) }), true);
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
      toast(t("editor.say.productLater"));
    }
    edited();
  }
  function takeFile(f: File | undefined) {
    if (!f || !f.type.startsWith("image/")) return;
    if (s.adId) toast(t("editor.say.photoLater"));
    dropCut();
    s.photoNote = null;
    s.photoFile = f;
    s.photoUrl = URL.createObjectURL(f);
    s.hasPhoto = true;
    if (s.phase === "done") edited();
    paint();
  }
  function chooseLang(l: Lang) {
    if (s.adId) {
      if (l !== s.lang) toast(t("editor.say.language"));
      return;
    }
    s.lang = l;
    refreshPost();
    paint();
  }
  /** Add a chip to the features or the allowed claims; false when the list is full. */
  function addChip(list: "feat" | "claims", text: string): boolean {
    const arr = s[list];
    if (arr.length >= 20) {
      toast(t("editor.say.fullList"));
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
        const brand = await api.ensureBrand(s.form.brand.trim() || t("editor.default.brand", { lng: s.lang }));
        s.brandId = brand.id;
        await api.uploadLogo(brand.id, f);
        s.logoFile = null;
        await saveNow();
        dropPreview();
        setSave(() => t("editor.save.logo"));
      } catch (err) {
        setSave(() => t("editor.save.logoFailed", { reason: errorText(err) }), true);
      }
    }
  }

  /* ---------- remove background (u2netp in the browser; only when the user presses the button) ---------- */
  /** What the server says about the product's photo. */
  function knowPhoto(product: Product | undefined) {
    s.photoSha = product?.image_sha256 ?? "";
    s.hasCutout = !!product?.has_cutout;
    s.cutVersion = product?.updated_at ?? "";
  }
  /** Whether the photo in the form is the one of the saved ad; a newly chosen one is not on the server yet. */
  const photoOnAd = () => s.phase === "done" && s.productId != null && (!s.photoFile || s.photoFile === s.photoStored);
  /** Whether the photo is shown without its background. */
  const cutOn = () => (photoOnAd() ? s.hasCutout && !!s.doc.design.cutout : !!s.cutKept);
  /** The photo for the form, with or without its background. */
  const thumb = () =>
    photoOnAd() && s.productId != null && cutOn()
      ? api.cutoutUrl(s.productId, s.cutVersion)
      : (s.cutKept?.url ?? s.photoUrl);
  function dropCut() {
    if (s.cutKept) URL.revokeObjectURL(s.cutKept.url);
    if (s.cutPend) URL.revokeObjectURL(s.cutPend.url);
    s.cutKept = null;
    s.cutPend = null;
    s.cutBusy = false;
  }
  const cutShown = () => cutoutEnabled() && cutoutSupported() && s.hasPhoto && (!!s.photoFile || photoOnAd());
  const cutMsg = (m: string) => {
    s.cutMsg = m || "";
    paint();
  };
  const cutFailed = (e: unknown) => {
    console.warn(e);
    const reason = e instanceof ApiError ? errorText(e) : e instanceof Error ? e.message : String(e);
    cutMsg(t("editor.cut.failed", { reason: reason.slice(0, 140) }));
  };
  /** Send the photo from the form, and keep the server's remark about its size for under the photo. */
  async function storePhoto(productId: number, file: File): Promise<void> {
    const remark = (words: string | undefined) => {
      if (file === s.photoFile) s.photoNote = words ?? null; // else the user picked another photo meanwhile
    };
    try {
      const { product, warnings = [] } = await api.uploadPhoto(productId, await prepareForUpload(file));
      knowPhoto(product);
      remark(warnings.map(({ code }) => PHOTO_WORDS[code]).find(Boolean));
    } catch (e) {
      const words = e instanceof ApiError ? PHOTO_WORDS[e.code ?? ""] : undefined;
      if (!words) throw e;
      remark(words);
      throw new PhotoRefused(words, e);
    }
  }
  /** Send the kept cut-out of a photo that was just uploaded; without it the ad shows the original photo. */
  async function storeCut(productId: number, cutout: Blob): Promise<boolean> {
    try {
      knowPhoto(await api.uploadCutout(productId, cutout, s.photoSha));
      return true;
    } catch (e) {
      cutFailed(e);
      return false;
    }
  }
  async function removeBg() {
    if (s.cutBusy) return;
    if (photoOnAd() && s.hasCutout) {
      s.cutMsg = t("editor.cut.done");
      dispatch({ type: "cutout", on: true }); // it was removed before: nothing to work out again
      return;
    }
    s.cutBusy = true;
    cutMsg(t("editor.cut.ready"));
    const file = s.photoFile;
    try {
      const photo = file ?? (await api.photoFile(s.productId ?? 0));
      const blob = await removeBackground(photo, cutMsg);
      if (file !== s.photoFile) return; // the user picked another photo meanwhile
      s.cutPend = { blob, url: URL.createObjectURL(blob) };
      cutMsg(t("editor.cut.ask"));
    } catch (e) {
      cutFailed(e);
    }
    s.cutBusy = false;
    paint();
  }
  async function cutKeep() {
    if (!s.cutPend || s.cutBusy) return;
    if (!photoOnAd() || s.productId == null) {
      if (s.cutKept) URL.revokeObjectURL(s.cutKept.url);
      s.cutKept = s.cutPend;
      s.cutPend = null;
      s.cutMsg = t("editor.cut.done");
      if (s.phase === "done") edited();
      paint();
      return;
    }
    s.cutBusy = true;
    cutMsg(t("editor.save.saving"));
    try {
      knowPhoto(await api.uploadCutout(s.productId, s.cutPend.blob, s.photoSha));
      dropCut();
      s.cutMsg = t("editor.cut.done");
      dispatch({ type: "cutout", on: true });
    } catch (e) {
      s.cutBusy = false;
      cutFailed(e);
    }
  }
  function cutUndo() {
    if (!s.cutPend) return;
    URL.revokeObjectURL(s.cutPend.url);
    s.cutPend = null;
    cutMsg(t("editor.cut.nothing"));
  }
  function cutRevert() {
    if (!cutOn()) return;
    s.cutMsg = t("editor.cut.back");
    if (photoOnAd()) {
      dispatch({ type: "cutout", on: false });
      return;
    }
    dropCut();
    if (s.phase === "done") edited();
    paint();
  }

  /* ---------- pieces ---------- */
  const select = (piece: string | null) => {
    dispatch({ type: "select", piece });
  };
  function addText() {
    if (s.phase !== "done") {
      toast(t("editor.hint.none"));
      return;
    }
    if (Object.keys(s.doc.design.pieces).filter(isExtra).length >= spec.limits.max_extras) {
      toast(t("editor.say.fullTexts", { n: spec.limits.max_extras }));
      return;
    }
    const piece = `ex_${Date.now().toString(36)}${String(extraN++)}`;
    flushSync(() => {
      dispatch({ type: "addText", piece, words: t("editor.yourText", { lng: s.lang }) });
    });
    const box = $("tpText");
    if (box instanceof HTMLInputElement) {
      box.focus();
      box.select();
    }
  }
  function setBackground(background: string | null) {
    if (s.phase === "done") dispatch({ type: "background", background });
  }
  function chooseMood(mood: string) {
    s.aiMood = mood;
    paint();
  }
  async function paintAiBg() {
    if (!s.adId || s.phase !== "done") return;
    s.aiBusy = true;
    paint();
    try {
      if (saveTimer) await saveNow();
      const ad = await api.makeAiBackground(s.adId, s.aiMood);
      dispatch({ type: "background", background: ad.background }, true);
      dropPreview();
      setSavedPic(ad);
      toast(t("editor.say.background"));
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
    setSave(() => t("editor.save.asking"));
    try {
      if (saveTimer) await saveNow();
      const ad = await api.rewriteText(s.adId, k);
      applyAd(ad);
      setSave(() => t("editor.save.rewritten"));
    } catch (err) {
      setSave(() => "");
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
      s.approved = ad.approved;
      toast(t("editor.say.approved"));
    } catch (e) {
      toast(t("editor.say.approveFailed", { reason: errorWithRequestId(e) }));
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
      // the server sends it only while the approval is valid
      saveFile(await api.downloadAd(s.adId), pictureName(s.form.pname, s.doc.design.size));
      toast(t("editor.say.downloaded"));
    } catch (err) {
      toast(t("editor.say.downloadFailed", { reason: errorWithRequestId(err) }));
    } finally {
      s.exporting = false;
      paint();
    }
  }

  const onAd = createOnAd({ s, apply, dispatch, edited, settle, undo, redo, formInput, paint, preview: previewer.ask });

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
    s.postDirty[s.postPlat] = false;
    refreshPost();
    scheduleSave();
    toast(t("editor.post.rewritten"));
  }
  async function copyPost(box: HTMLTextAreaElement | null) {
    try {
      await navigator.clipboard.writeText(box?.value ?? "");
      toast(t("editor.post.copied"));
    } catch {
      box?.select();
      toast(t("editor.post.copyKeys"));
    }
  }

  // boot: the post text of an empty form
  refreshPost();

  return {
    ...onAd,
    s,
    api,
    priceStr,
    picture,
    dropPreview,
    approval,
    localIssues,
    cutShown,
    cutOn,
    thumb,
    toast,
    dispatch,
    undo,
    redo,
    settle,
    edited,
    select,
    addText,
    setBackground,
    chooseMood,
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
    setPostPlat,
    typePost,
    setPostInfo,
    resetPost,
    copyPost,
    refreshPost,
    saveIfPending,
    enter,
    leave,
  };
}

/** The page's session: its state `s` and all that can be done. */
export type Session = ReturnType<typeof makeSession>;
