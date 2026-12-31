import { useCallback, useEffect, useLayoutEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

import { limitOf, PLATFORMS } from "@/features/ads";
import type { Session } from "../session";

/** Make a text box exactly as tall as its text. */
function fitBox(t: HTMLTextAreaElement | null) {
  if (!t) return;
  t.style.height = "auto";
  t.style.height = `${String(t.scrollHeight + 4)}px`;
}
/** The text to post beside the picture, for each platform. */
export function PostCard({ ed }: { ed: Session }) {
  const { t } = useTranslation();
  const { s } = ed;
  const postRef = useRef<HTMLTextAreaElement>(null);
  const post = s.postTexts[s.postPlat] || "";
  const limit = limitOf(s.postPlat);

  /* the post box grows with its text */
  const fitPost = useCallback(() => {
    fitBox(postRef.current);
  }, []);
  useLayoutEffect(fitPost);
  useEffect(() => {
    // the text wraps again once the web fonts arrive, so measure again then
    const fonts = "fonts" in document ? document.fonts : null; // not in the test browser
    let live = true;
    void fonts?.ready.then(() => {
      if (live) fitPost();
    });
    fonts?.addEventListener("loadingdone", fitPost);
    return () => {
      live = false;
      fonts?.removeEventListener("loadingdone", fitPost);
    };
  }, [fitPost]);
  // ...and when the box gets wider or narrower (the column settles after the box was first measured)
  const postWidth = useRef<ResizeObserver | null>(null);
  const postBox = useCallback((t: HTMLTextAreaElement | null) => {
    postRef.current = t;
    postWidth.current?.disconnect();
    postWidth.current = null;
    if (!t || typeof ResizeObserver === "undefined") return;
    let w = t.clientWidth;
    postWidth.current = new ResizeObserver(() => {
      if (t.clientWidth === w) return;
      w = t.clientWidth;
      fitBox(t);
    });
    postWidth.current.observe(t);
  }, []);

  return (
    <details className="cr-card fold" id="secPost" open onToggle={fitPost}>
      <summary>{t("editor.post")}</summary>
      <p className="sec-t">{t("editor.post.lede")}</p>
      <div className="post-info">
        <div className="field">
          <label className="lbl" htmlFor="pVar">
            {t("editor.post.variations")}
          </label>
          <input
            id="pVar"
            className="inp"
            placeholder={t("editor.post.variationsExample")}
            value={s.postInfo.variations}
            onChange={(e) => {
              ed.setPostInfo("variations", e.target.value);
            }}
          />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pDel">
            {t("editor.post.delivery")}
          </label>
          <input
            id="pDel"
            className="inp"
            placeholder={t("editor.post.deliveryExample")}
            value={s.postInfo.delivery}
            onChange={(e) => {
              ed.setPostInfo("delivery", e.target.value);
            }}
          />
        </div>
        <div className="field post-wide">
          <label className="lbl" htmlFor="pOrd">
            {t("editor.post.order")}
          </label>
          <input
            id="pOrd"
            className="inp"
            placeholder={t("editor.post.orderExample")}
            value={s.postInfo.order}
            onChange={(e) => {
              ed.setPostInfo("order", e.target.value);
            }}
          />
        </div>
      </div>
      <div id="postPlats" className="post-plats" role="group" aria-label={t("editor.post.where")}>
        {PLATFORMS.map((p) => (
          <button
            type="button"
            className="chip-btn"
            data-plat={p.id}
            key={p.id}
            aria-pressed={p.id === s.postPlat}
            onClick={() => {
              ed.setPostPlat(p.id);
            }}
          >
            {p.label}
          </button>
        ))}
      </div>
      <p id="postHint" className="post-hint">
        {t(`editor.post.${s.postPlat}`)}
      </p>
      <textarea
        id="postText"
        ref={postBox}
        className="inp post-box"
        rows={10}
        aria-label={t("editor.post.text")}
        lang={s.lang}
        data-testid="post-text"
        value={post}
        maxLength={limit}
        aria-describedby="postLength"
        onChange={(e) => {
          ed.typePost(e.target.value);
        }}
      />
      <p id="postLength" className="post-hint">
        {t("editor.post.length", { used: post.length, limit })}
      </p>
      <div className="post-actions">
        <button type="button" id="postCopy" className="btn sm" onClick={() => void ed.copyPost(postRef.current)}>
          {t("editor.post.copy")}
        </button>
        <button type="button" id="postReset" className="btn-line sm" onClick={ed.resetPost}>
          {t("editor.post.again")}
        </button>
      </div>
    </details>
  );
}
