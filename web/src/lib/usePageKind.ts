import { useEffect } from "react";

/**
 * Marks the page on <body> as data-page="react" (a real React page) or data-page="legacy" (old markup run by the old script).
 * Anyone can read it in the browser's Elements tab, and scripts/page_kinds.py checks it in CI.
 */
export function usePageKind(kind: "react" | "legacy"): void {
  useEffect(() => {
    document.body.dataset.page = kind;
    return () => {
      delete document.body.dataset.page;
    };
  }, [kind]);
}
