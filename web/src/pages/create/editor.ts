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
import {
  buildLayout,
  computeChecks,
  createPreviewer,
  digits,
  drawPreview,
  editorReducer,
  isExtra,
  loadLayout,
  newEditor,
  startPieces,
  stripClaims,
  SYM,
  type Corner,
  type EditorAction,
  type Lang,
  type Phase,
  type Piece,
  type PreviewChange,
  type RenderSpec,
  type Size,
  type Texts,
} from "@/features/editor";
import { buildPost, PLATFORMS, type PlatformId } from "@/legacy/pages/postText";
export type FormField = "pname" | "price" | "cur" | "orig" | "unit" | "brand";
export interface AiInfo {
  available: boolean;
  daily_limit: number;
  moods: Array<{ key: string; label: string }>;
}
/** A piece being dragged, or resized by one of its corners. */
interface Drag {
  piece: string;
  corner: Corner | null;
  from: Piece;
  /** The size of the piece on the screen, in percent of the ad. */
  box: { w: number; h: number };
  canvas: DOMRect;
  sx: number;
  sy: number;
  moved: boolean;
}
/** The photo being pushed about inside its frame; `ex` and `ey` are the pixels that do not show. */
interface Pan {
  sx: number;
  sy: number;
  fx: number;
  fy: number;
  ex: number;
  ey: number;
  moved: boolean;
}

/** The pause after the last change before the draft is saved; every save is a new version of the ad. */
export const AUTOSAVE_DELAY = 1500;
const DRAG_START = 3; // pixels: a finger is never quite still, and a tap is not a drag
const DOUBLE_TAP = 450; // milliseconds between two taps
const NUDGE = 1; // percent of the ad for each press of an arrow key
const BIG_NUDGE = 10; // the same with Shift

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T | null;

export function makeEditor(paint: () => void, spec: RenderSpec) {
  const api = createAdsApi(); // the server: brand, product, photo and ad

  const s = {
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
    cutKept: null as string | null,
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
  const settle = () => dispatch({ type: "settle" });
  const undo = () => dispatch({ type: "undo" }, true);
  const redo = () => dispatch({ type: "redo" }, true);

  /* ---------- post text (Facebook format and others), written from what the user entered ---------- */
  function postFacts() {
    return {
      headline: s.doc.design.words.headline || "",
      name: s.form.pname.trim() || "Your product",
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
      layout: buildLayout(design.pieces, design.words, design.panel, design.adColour) as PreviewChange["layout"],
      ...(Object.fromEntries(words) as { headline?: string; tagline?: string; cta?: string }),
    };
  }
  function scheduleSave() {
    if (!s.adId || s.phase !== "done" || s.creating) return;
    if (saveTimer) clearTimeout(saveTimer);
    setSave("Saving…");
    saveTimer = setTimeout(saveNow, AUTOSAVE_DELAY);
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
    dispatch({ type: "words", words: stripClaims(s.doc.design.words) });
    toast("Claim removed.");
  }
  const localIssues = () => computeChecks(s.doc.design.words, s.claims).filter((c) => c.s === "attn");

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
    };
    const pieces = startPieces(spec, size);
    const layout = loadLayout(ad.layout, pieces, words); // puts the saved places and the added texts in both
    apply({
      type: "open",
      design: {
        size,
        template: (spec.templates.find((t) => t.key === ad.template) ?? spec.templates[0]).key,
        background: known(ad.background) ? ad.background : null,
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
    document.documentElement.lang = s.lang === "bn" ? "bn" : "en";
    s.phase = "done";
    s.approved = !!ad.approved;
    s.report = null;
    openDesign(ad);
    loadPost(ad.post);
    setSavedPic(ad);
    setSave("Saved to your account.");
    paint();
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
    apply({ type: "select", piece: null });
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
        size: s.doc.design.size,
        template: s.doc.design.template,
        background: s.doc.design.background,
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
  const select = (piece: string | null) => dispatch({ type: "select", piece });
  function addText() {
    if (s.phase !== "done") {
      toast("Create your ad first.");
      return;
    }
    if (Object.keys(s.doc.design.pieces).filter(isExtra).length >= spec.limits.max_extras) {
      toast(`You can add up to ${spec.limits.max_extras} extra texts.`);
      return;
    }
    const piece = "ex_" + Date.now().toString(36) + extraN++;
    flushSync(() => dispatch({ type: "addText", piece, words: "Your text" }));
    const t = $<HTMLInputElement>("tpText");
    t?.focus();
    t?.select();
  }
  function setBackground(background: string | null) {
    if (s.phase === "done") dispatch({ type: "background", background });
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
      a.download = `${slug}-${s.doc.design.size}.png`;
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
    apply({ type: "settle" }); // an interrupted drag takes back only itself
    const handle = target.closest<HTMLElement>("[data-c]");
    const el = target.closest<HTMLElement>("[data-el]");
    const frame = target.closest<HTMLElement>("[data-photo]");
    const { design, selected } = s.doc;
    if (!el && !(frame && handle)) {
      if (frame && selected === "photo") startPan(e, frame);
      if (pan) hold(e, canvas);
      else select(frame ? "photo" : null);
      return;
    }
    const piece = el?.dataset.el ?? "photo";
    const seen = (el ?? frame!).getBoundingClientRect();
    const r = canvas.getBoundingClientRect();
    drag = {
      piece,
      corner: (handle?.dataset.c as Corner | undefined) ?? null,
      from: design.pieces[piece],
      box: { w: (seen.width / r.width) * 100, h: (seen.height / r.height) * 100 },
      canvas: r,
      sx: e.clientX,
      sy: e.clientY,
      moved: false,
    };
    hold(e, canvas);
    select(piece);
  }
  function hold(e: PointerEvent, canvas: HTMLElement) {
    canvas.setPointerCapture(e.pointerId);
    e.preventDefault();
  }
  /** Push the photo about inside its frame, once its own size is known. */
  function startPan(e: PointerEvent, frame: HTMLElement) {
    const im = $("thumb")?.querySelector("img"); // the same photo, whose own size the picture does not tell
    if (!im || !im.naturalWidth) return;
    const r = frame.getBoundingClientRect();
    const { fx = 50, fy = 50, zoom = 1 } = s.doc.design.pieces.photo;
    const ratio = Math.max(r.width / im.naturalWidth, r.height / im.naturalHeight) * zoom;
    pan = {
      sx: e.clientX,
      sy: e.clientY,
      fx,
      fy,
      ex: im.naturalWidth * ratio - r.width,
      ey: im.naturalHeight * ratio - r.height,
      moved: false,
    };
  }
  function pointerMove(e: PointerEvent) {
    const held = pan ?? drag;
    if (!held) return;
    const dx = e.clientX - held.sx,
      dy = e.clientY - held.sy;
    if (!held.moved && Math.hypot(dx, dy) < DRAG_START) return;
    held.moved = true;
    if (pan) {
      const fx = pan.ex > 1 ? pan.fx - (dx / pan.ex) * 100 : pan.fx,
        fy = pan.ey > 1 ? pan.fy - (dy / pan.ey) * 100 : pan.fy;
      apply({ type: "photo", focus: { fx, fy }, live: true });
    } else if (drag) {
      const { piece, corner, from, box, canvas } = drag;
      const by = { dx: (dx / canvas.width) * 100, dy: (dy / canvas.height) * 100 };
      apply(
        corner
          ? { type: "resize", piece, corner, from, box, ...by, live: true }
          : { type: "move", piece, x: from.x + by.dx, y: from.y + by.dy, live: true },
      );
    }
    previewer.ask(); // saved when it is let go
    paint();
  }
  function pointerUp() {
    const held = pan ?? drag;
    const tapped = drag && !drag.moved && !drag.corner ? drag.piece : null;
    pan = null;
    drag = null;
    if (held?.moved) {
      apply({ type: "settle" });
      edited();
    } else if (tapped && tapped !== "photo") {
      // two quick taps on a piece: type straight into it, like Canva
      const now = Date.now();
      const again = lastTap && lastTap.k === tapped && now - lastTap.t < DOUBLE_TAP;
      lastTap = again ? null : { k: tapped, t: now };
      if (again) setTimeout(() => startEdit(tapped), 0);
    }
  }
  /** The system took the pointer away (a call, a gesture): the piece goes back to where it was. */
  function pointerCancel() {
    const moved = (pan ?? drag)?.moved;
    pan = null;
    drag = null;
    if (!moved) return;
    apply({ type: "cancel" });
    previewer.ask();
    paint();
  }

  /* ---------- the keyboard ---------- */
  const TYPED_IN = "[contenteditable=true],[contenteditable=plaintext-only]";
  function keyDown(e: KeyboardEvent) {
    const target = e.target as HTMLElement;
    if (target.closest(TYPED_IN)) return;
    const piece =
      target.closest<HTMLElement>("[data-el]")?.dataset.el ?? (target.closest("[data-photo]") ? "photo" : null);
    if (!piece) return;
    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      flushSync(() => dispatch({ type: "hide", piece }));
      document.querySelector<HTMLElement>(`[data-vis="${piece}"]`)?.focus(); // Show, so the same key press can be undone
      return;
    }
    const by = e.shiftKey ? BIG_NUDGE : NUDGE;
    const way = ({ ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] } as const)[
      e.key as "ArrowLeft"
    ] as readonly [number, number] | undefined;
    if (way) {
      e.preventDefault();
      apply({ type: "select", piece });
      dispatch({ type: "nudge", piece, dx: way[0] * by, dy: way[1] * by, live: true });
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault(); // Space would scroll the page
      select(piece);
    }
  }
  /** A held arrow key is one undo step. */
  function keyUp(e: KeyboardEvent) {
    if (e.key.startsWith("Arrow") && !(e.target as HTMLElement).closest(TYPED_IN)) settle();
  }
  /** Ctrl or Cmd with Z and Y, anywhere on the page but in a box one types in: that has its own undo. */
  function shortcut(e: KeyboardEvent) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || s.phase !== "done") return;
    const target = e.target as HTMLElement;
    const text =
      "input:not([type=range],[type=color],[type=checkbox],[type=file]),textarea,select,dialog,[role=dialog]";
    if (target.closest?.(`${text},${TYPED_IN}`)) return;
    const key = e.key.toLowerCase();
    if (key !== "z" && key !== "y") return;
    e.preventDefault();
    if (key === "y" || e.shiftKey) redo();
    else undo();
  }

  /* double-click a piece to type straight into it */
  function startEdit(k: string) {
    if (s.phase !== "done") return;
    flushSync(() => select(k));
    const sp = document.querySelector<HTMLElement>(`#canvas [data-ed="${k}"]`);
    if (!sp) return;
    s.typingIn = true;
    const price = s.form.price;
    apply({ type: "settle" }); // what is typed now is a step of its own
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
        if (k === "price") s.form.price = price;
        else apply({ type: "cancel" });
      }
      sp.contentEditable = "false";
      box.style.userSelect = "";
      s.editGen++; // the typed-in text node is replaced by a fresh one
      apply({ type: "settle" });
      edited(!keep); // also when the old words are back: the typed ones may have been saved meanwhile
    };
    sp.addEventListener("input", () => {
      const t = sp.textContent || "";
      if (k === "price") {
        formInput("price", t.replace(/[০-৯]/g, (d) => String("০১২৩৪৫৬৭৮৯".indexOf(d))).replace(/[^0-9.,]/g, ""));
      } else apply({ type: "text", piece: k, value: t, live: true });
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

  // boot: the post text of an empty form
  refreshPost();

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
    dispatch,
    undo,
    redo,
    settle,
    edited,
    select,
    addText,
    setBackground,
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
    keyUp,
    shortcut,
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
