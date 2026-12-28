import { useMemo } from "react";

import { CURRENCIES } from "@/shared/lib/money";

import { Chips } from "./Chips";
import type { FormField, Session } from "../session";

/** The product photo in the form, or a drawn stand-in before there is one. */
function PhotoArt({ ed }: { ed: Session }) {
  const { s } = ed;
  if (!s.photoUrl)
    return (
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="xMidYMid slice"
        style={{ width: "100%", height: "100%" }}
        role="img"
        aria-label="Product photo placeholder"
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
      src={s.cutKept || s.photoUrl}
      alt="Your product"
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
      <summary>Product info</summary>
      <form
        id="form"
        onSubmit={(e) => {
          e.preventDefault();
        }}
        autoComplete="off"
      >
        <div className="field">
          <span className="lbl" id="lPhoto">
            Photo
          </span>
          <label id="drop" className="drop" ref={dropArea}>
            <span id="thumb" className="thumb">
              {s.hasPhoto ? <PhotoArt ed={ed} /> : <UploadIcon />}
            </span>
            <span className="drop-t">
              <b>Add a photo</b>
              <small>JPG or PNG</small>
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
          <div id="cut" className="cut" hidden={!ed.cutShown()}>
            <button
              type="button"
              id="rmBg"
              className="btn-line sm"
              hidden={!!(s.cutPend || s.cutKept)}
              disabled={s.cutBusy}
              onClick={() => void ed.removeBg()}
            >
              Remove background
            </button>
            <div id="cutPrev" className="cut-prev" hidden={!s.cutPend}>
              <img id="cutImg" alt="Your product without its background" src={s.cutPend?.url} />
              <div className="cut-actions">
                <button type="button" id="cutKeep" className="btn sm" onClick={ed.cutKeep}>
                  Keep
                </button>
                <button type="button" id="cutUndo" className="btn-line sm" onClick={ed.cutUndo}>
                  Undo
                </button>
              </div>
            </div>
            <button type="button" id="cutRevert" className="btn-line sm" hidden={!s.cutKept} onClick={ed.cutRevert}>
              Undo remove background
            </button>
            <p id="cutMsg" className="sec-t" aria-live="polite">
              {s.cutMsg}
            </p>
          </div>
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pname">
            Product name
          </label>
          <input
            id="pname"
            data-testid="product-name"
            className="inp"
            placeholder="e.g. Pure mustard oil"
            {...field("pname")}
          />
        </div>
        <div className="row2">
          <div className="field">
            <label className="lbl" htmlFor="price">
              Price
            </label>
            <input
              id="price"
              data-testid="product-price"
              inputMode="decimal"
              className="inp"
              placeholder="e.g. 285"
              {...field("price")}
            />
          </div>
          <div className="field">
            <label className="lbl" htmlFor="cur">
              Currency
            </label>
            <select id="cur" className="inp" {...field("cur")}>
              {CURRENCIES.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
        </div>
        <details className="more">
          <summary data-testid="more-options">More options</summary>
          <div className="more-body">
            <div className="field">
              <label className="lbl" htmlFor="brand">
                Brand
              </label>
              <input
                id="brand"
                data-testid="brand-name"
                className="inp"
                list="brandList"
                placeholder="Your shop or brand name"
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
                Brand logo <small>(shown on the ad)</small>
              </span>
              <label className="logo-pick">
                <span id="logoThumb" className="logo-thumb">
                  {s.logoUrl ? <img src={s.logoUrl} alt="" /> : "+"}
                </span>
                <span className="drop-t">
                  <b id="logoName">{s.logoUrl ? "Change your logo" : "Add your logo"}</b>
                  <small>PNG with a clear background looks best</small>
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
                  Old price <small>(optional)</small>
                </label>
                <input id="orig" inputMode="decimal" className="inp" {...field("orig")} />
              </div>
              <div className="field">
                <label className="lbl" htmlFor="unit">
                  Unit
                </label>
                <input id="unit" className="inp" placeholder="e.g. 500 g" {...field("unit")} />
              </div>
            </div>
            <div className="field">
              <span className="lbl" id="lLang">
                Ad language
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
                  Key features
                </label>
                <span id="featCnt" className="sec-t">
                  {`${String(s.feat.length)}/20`}
                </span>
              </div>
              <Chips ed={ed} list="feat" id="feat" inputId="featIn" label="Add a feature, then press Enter" />
            </div>
            <div className="field">
              <label className="lbl" htmlFor="clIn">
                Claims you allow <small>(the ad may only say these)</small>
              </label>
              <Chips ed={ed} list="claims" id="claims" inputId="clIn" label="Add an allowed claim, then press Enter" />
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
          Create my ad
        </button>
        <p className="note">The AI never changes your photo or price.</p>
      </form>
    </details>
  );
}
