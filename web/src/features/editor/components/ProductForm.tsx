import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { CURRENCIES } from "@/shared/lib/money";

import { Chips } from "./Chips";
import type { FormField, Session } from "../session";

/** The product photo in the form, or a drawn stand-in before there is one. */
function PhotoArt({ ed }: { ed: Session }) {
  const { t } = useTranslation();
  const { s } = ed;
  if (!s.photoUrl)
    return (
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="xMidYMid slice"
        style={{ width: "100%", height: "100%" }}
        role="img"
        aria-label={t("editor.photo.none")}
      >
        <rect width="100" height="100" fill="#e9dfc4" />
        <rect y="68" width="100" height="32" fill="#cdb98a" />
        <rect x="40" y="26" width="20" height="46" rx="6" fill="#c8841a" />
        <rect x="45" y="14" width="10" height="14" rx="2" fill="#8a5a10" />
        <rect x="42" y="42" width="16" height="18" rx="2" fill="#f6f0e4" />
        <ellipse cx="50" cy="74" rx="16" ry="3" fill="rgba(0,0,0,.15)" />
      </svg>
    );
  return (
    <img
      src={ed.thumb() ?? undefined}
      alt={t("editor.photo.yours")}
      draggable={false}
      style={{ width: "100%", height: "100%", objectFit: "cover" }}
    />
  );
}

const UploadIcon = () => (
  <svg
    className="m-auto mt-5 h-6 w-6 opacity-60"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    viewBox="0 0 24 24"
  >
    <path d="M12 16V5M7 9l5-5 5 5M5 19h14" />
  </svg>
);

/** A photo can also be dropped here; with the keyboard, the file box inside does the same. */
const acceptsDrop = (takeFile: Session["takeFile"]) => (area: HTMLElement | null) => {
  const over = (event: DragEvent) => {
    event.preventDefault(); // or the browser would open the picture instead
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    takeFile(event.dataTransfer?.files[0]);
  };
  area?.addEventListener("dragover", over);
  area?.addEventListener("drop", drop);
  return () => {
    area?.removeEventListener("dragover", over);
    area?.removeEventListener("drop", drop);
  };
};

/** The facts of the product, its photo and the button that makes the ad. */
export function ProductForm({ ed }: { ed: Session }) {
  const { t } = useTranslation();
  const { s } = ed;
  const dropArea = useMemo(() => acceptsDrop(ed.takeFile), [ed]);
  const field = (f: FormField) => ({
    value: s.form[f],
    onChange: (e: { target: { value: string } }) => {
      ed.formInput(f, e.target.value);
    },
  });
  return (
    <details className="cr-card fold" id="secProduct" open>
      <summary>{t("editor.product")}</summary>
      <form
        id="form"
        onSubmit={(e) => {
          e.preventDefault();
        }}
        autoComplete="off"
      >
        <div className="field">
          <span className="lbl" id="lPhoto">
            {t("products.photo")}
          </span>
          <label id="drop" className="drop" ref={dropArea}>
            <span id="thumb" className="thumb">
              {s.hasPhoto ? <PhotoArt ed={ed} /> : <UploadIcon />}
            </span>
            <span className="drop-t">
              <b>{t("editor.photo.add")}</b>
              <small>{t("editor.photo.types")}</small>
            </span>
            <input
              id="photo"
              data-testid="photo-input"
              type="file"
              accept="image/*"
              className="sr-only"
              aria-labelledby="lPhoto"
              onChange={(e) => {
                ed.takeFile(e.target.files?.[0]);
              }}
            />
          </label>
          <p data-testid="photo-note" className="sec-t" aria-live="polite">
            {s.photoNote && t(s.photoNote)}
          </p>
          <div id="cut" className="cut" hidden={!ed.cutShown()}>
            <button
              type="button"
              id="rmBg"
              data-testid="remove-background"
              className="btn-line sm"
              hidden={!!s.cutPend || ed.cutOn()}
              disabled={s.cutBusy}
              onClick={() => void ed.removeBg()}
            >
              {t("editor.cut.remove")}
            </button>
            <div id="cutPrev" className="cut-prev" hidden={!s.cutPend}>
              <img id="cutImg" alt={t("editor.cut.alt")} src={s.cutPend?.url} />
              <div className="cut-actions">
                <button
                  type="button"
                  id="cutKeep"
                  data-testid="keep-cutout"
                  className="btn sm"
                  disabled={s.cutBusy}
                  onClick={() => void ed.cutKeep()}
                >
                  {t("editor.cut.keep")}
                </button>
                <button type="button" id="cutUndo" className="btn-line sm" onClick={ed.cutUndo}>
                  {t("editor.cut.undo")}
                </button>
              </div>
            </div>
            <button
              type="button"
              id="cutRevert"
              data-testid="undo-cutout"
              className="btn-line sm"
              hidden={!ed.cutOn()}
              onClick={ed.cutRevert}
            >
              {t("editor.cut.revert")}
            </button>
            <p id="cutMsg" data-testid="cutout-message" className="sec-t" aria-live="polite">
              {s.cutMsg}
            </p>
          </div>
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pname">
            {t("products.name")}
          </label>
          <input
            id="pname"
            data-testid="product-name"
            className="inp"
            placeholder={t("editor.name.example")}
            {...field("pname")}
          />
        </div>
        <div className="row2">
          <div className="field">
            <label className="lbl" htmlFor="price">
              {t("products.price")}
            </label>
            <input
              id="price"
              data-testid="product-price"
              inputMode="decimal"
              className="inp"
              placeholder={t("editor.price.example")}
              {...field("price")}
            />
          </div>
          <div className="field">
            <label className="lbl" htmlFor="cur">
              {t("products.currency")}
            </label>
            <select id="cur" className="inp" {...field("cur")}>
              {CURRENCIES.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
        </div>
        <details className="more">
          <summary data-testid="more-options">{t("editor.more")}</summary>
          <div className="more-body">
            <div className="field">
              <label className="lbl" htmlFor="brand">
                {t("products.brand")}
              </label>
              <input
                id="brand"
                data-testid="brand-name"
                className="inp"
                list="brandList"
                placeholder={t("editor.brand.example")}
                autoComplete="off"
                {...field("brand")}
              />
              <datalist id="brandList">
                {s.brands.map((b, i) => (
                  <option value={b} key={i} />
                ))}
              </datalist>
            </div>
            <div className="field">
              <span className="lbl" id="lLogo">
                {t("editor.logo")} <small>{t("editor.logo.where")}</small>
              </span>
              <label className="logo-pick">
                <span id="logoThumb" className="logo-thumb">
                  {s.logoUrl ? <img src={s.logoUrl} alt="" /> : "+"}
                </span>
                <span className="drop-t">
                  <b id="logoName">{s.logoUrl ? t("editor.logo.change") : t("editor.logo.add")}</b>
                  <small>{t("editor.logo.best")}</small>
                </span>
                <input
                  id="logoIn"
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  className="sr-only"
                  aria-labelledby="lLogo"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    void ed.takeLogo(f);
                  }}
                />
              </label>
            </div>
            <div className="row2">
              <div className="field">
                <label className="lbl" htmlFor="orig">
                  {t("products.original")} <small>{t("editor.optional")}</small>
                </label>
                <input id="orig" inputMode="decimal" className="inp" {...field("orig")} />
              </div>
              <div className="field">
                <label className="lbl" htmlFor="unit">
                  {t("products.unit")}
                </label>
                <input id="unit" className="inp" placeholder={t("editor.unit.example")} {...field("unit")} />
              </div>
            </div>
            <div className="field">
              <span className="lbl" id="lLang">
                {t("editor.adLanguage")}
              </span>
              <div className="seg-row" role="group" aria-labelledby="lLang">
                <button
                  type="button"
                  className="chip-btn"
                  data-lang="en"
                  aria-pressed={s.lang === "en"}
                  onClick={() => {
                    ed.chooseLang("en");
                  }}
                >
                  English
                </button>
                <button
                  type="button"
                  className="chip-btn"
                  data-lang="bn"
                  aria-pressed={s.lang === "bn"}
                  style={{ fontFamily: '"Hind Siliguri", sans-serif' }}
                  onClick={() => {
                    ed.chooseLang("bn");
                  }}
                >
                  বাংলা
                </button>
              </div>
            </div>
            <div className="field">
              <div className="lbl-row">
                <label className="lbl" htmlFor="featIn">
                  {t("products.features")}
                </label>
                <span id="featCnt" className="sec-t">
                  {`${String(s.feat.length)}/20`}
                </span>
              </div>
              <Chips ed={ed} list="feat" id="feat" inputId="featIn" label={t("editor.features.add")} />
            </div>
            <div className="field">
              <label className="lbl" htmlFor="clIn">
                {t("products.claims")} <small>{t("editor.claims.only")}</small>
              </label>
              <Chips ed={ed} list="claims" id="claims" inputId="clIn" label={t("editor.claims.add")} />
            </div>
          </div>
        </details>
        <button
          id="createBtn"
          data-testid="create-ad"
          type="button"
          className="btn big"
          onClick={() => void ed.createDraft()}
        >
          {t("editor.create")}
        </button>
        <p className="note">{t("editor.promise")}</p>
      </form>
    </details>
  );
}
