import { useCallback, useEffect, useLayoutEffect, useRef } from "react";

import { PLATFORMS } from "@/legacy/pages/postText";
import type { Session } from "../session";

/** Make a text box exactly as tall as its text. */
function fitBox(t: HTMLTextAreaElement | null) {
  if (!t) return;
  t.style.height = "auto";
  t.style.height = `${String(t.scrollHeight + 4)}px`;
}
/** The text to post beside the picture, for each platform. */
export function PostCard({ ed }: { ed: Session }) {
  const { s } = ed;
  const postRef = useRef<HTMLTextAreaElement>(null);
  const hint = PLATFORMS.find((p) => p.id === s.postPlat)?.hint ?? "";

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
      <summary>Product description for your post</summary>
      <p className="sec-t">
        Written for you from everything you entered. Fill in the details below, then pick where you will post. You can
        change the text.
      </p>
      <div className="post-info">
        <div className="field">
          <label className="lbl" htmlFor="pVar">
            Colours / sizes
          </label>
          <input
            id="pVar"
            className="inp"
            placeholder="e.g. Red, Blue / S, M, L"
            value={s.postInfo.variations}
            onChange={(e) => {
              ed.setPostInfo("variations", e.target.value);
            }}
          />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pDel">
            Delivery
          </label>
          <input
            id="pDel"
            className="inp"
            placeholder="Available all over Bangladesh."
            value={s.postInfo.delivery}
            onChange={(e) => {
              ed.setPostInfo("delivery", e.target.value);
            }}
          />
        </div>
        <div className="field post-wide">
          <label className="lbl" htmlFor="pOrd">
            How to order
          </label>
          <input
            id="pOrd"
            className="inp"
            placeholder="Inbox us to place your order!"
            value={s.postInfo.order}
            onChange={(e) => {
              ed.setPostInfo("order", e.target.value);
            }}
          />
        </div>
      </div>
      <div id="postPlats" className="post-plats" role="group" aria-label="Where you will post">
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
        {hint}
      </p>
      <textarea
        id="postText"
        ref={postBox}
        className="inp post-box"
        rows={10}
        aria-label="Post text"
        data-testid="post-text"
        value={s.postTexts[s.postPlat] || ""}
        onChange={(e) => {
          ed.typePost(e.target.value);
        }}
      />
      <div className="post-actions">
        <button type="button" id="postCopy" className="btn sm" onClick={() => void ed.copyPost(postRef.current)}>
          Copy text
        </button>
        <button type="button" id="postReset" className="btn-line sm" onClick={ed.resetPost}>
          Write it again from my details
        </button>
      </div>
    </details>
  );
}
