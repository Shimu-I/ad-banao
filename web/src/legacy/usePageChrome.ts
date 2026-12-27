import { useEffect } from "react";

import "@/legacy/compat.css";
import shell from "@/legacy/shell.css?raw";

/** The letters of the old design; a page may name more. The design system brings its own fonts (tokens.css). */
const SHARED_FONTS =
  "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,500;0,8..60,600;0,8..60,700;1,8..60,500;1,8..60,600&family=Hind+Siliguri:wght@400;500;600;700&family=Noto+Serif+Bengali:wght@500;600;700&display=swap";

export interface PageChrome {
  title: string;
  css: string;
  fonts?: string[];
  bodyClass?: string;
}

/**
 * What a whole page needs around its markup: the styles the old pages share (shell.css), the stylesheet of that page, its web fonts, the page title
 * and the body class. It is put in place when the page opens and taken away when the page closes,
 * so one page's styles never touch another's.
 */
export function usePageChrome({ title, css, fonts = [], bodyClass = "" }: PageChrome): void {
  useEffect(() => {
    const undo: Array<() => void> = [];
    for (const href of [SHARED_FONTS, ...fonts]) {
      // Fonts stay in the head after the page closes, so coming back to a page (or the next page asking for the
      // same files) never fetches them again and the text does not flash in a different font.
      if (document.head.querySelector(`link[rel="stylesheet"][href="${href}"]`)) continue;
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = href;
      document.head.appendChild(link);
    }
    const style = document.createElement("style");
    style.textContent = shell + css;
    document.head.appendChild(style);
    undo.push(() => style.remove());

    const prevClass = document.body.className;
    document.body.className = bodyClass;
    undo.push(() => {
      document.body.className = prevClass;
    });
    return () => undo.forEach((f) => f());
    // The page's css, fonts and class never change while it is open.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const prev = document.title;
    document.title = title;
    return () => {
      document.title = prev;
    };
  }, [title]);
}
