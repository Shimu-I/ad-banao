import type { AnyRouter } from "@tanstack/react-router";

import { appLinkTarget, go, registerNavigator, SAME_PAGE, warmOnce } from "@/lib/nav";

const BASE = "/next";
// The pages a signed-in person moves between all day: fetched in the background once the first page is quiet.
const COMMON = ["/dashboard", "/create", "/profile"];
const FONT_SHEETS = ["https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap"];

function routePath(href: string): string {
  const path = href.split(/[?#]/)[0].replace(/\/$/, "");
  return (path.startsWith(BASE) ? path.slice(BASE.length) : path) || "/";
}

function saveData(): boolean {
  const c = (navigator as unknown as { connection?: { saveData?: boolean; effectiveType?: string } }).connection;
  return !!c && (c.saveData === true || c.effectiveType === "slow-2g" || c.effectiveType === "2g");
}

/**
 * Make page changes feel instant: links open without a reload, the next page's code is fetched while the pointer is
 * still on its way to the link, and the common pages are fetched when the browser is idle.
 */
export function installNavigation(router: AnyRouter): void {
  registerNavigator((to) => {
    void router.history.push(to);
  });

  const warm = (a: HTMLAnchorElement | null) => {
    const target = appLinkTarget(a);
    if (!target) return;
    const path = routePath(target);
    warmOnce(path, () => {
      void router.preloadRoute({ to: path as never }).catch(() => warmedFailed(path));
    });
  };
  const warmedFailed = (path: string) => void path; // the click will try again and show the real error

  const linkOf = (e: Event) => (e.target as Element | null)?.closest?.("a") as HTMLAnchorElement | null;
  for (const type of ["pointerover", "focusin", "touchstart"] as const)
    document.addEventListener(type, (e) => warm(linkOf(e)), { passive: true });

  document.addEventListener("click", (e) => {
    const a = linkOf(e);
    const target = appLinkTarget(a, e);
    if (target === null) return;
    e.preventDefault();
    if (target === SAME_PAGE)
      window.scrollTo({ top: 0 }); // already here: no reload, just back to the top
    else go(target);
  });

  if (saveData()) return;
  const idle = (fn: () => void) =>
    "requestIdleCallback" in window
      ? (window as Window).requestIdleCallback(fn, { timeout: 4000 })
      : setTimeout(fn, 1500);
  const start = () =>
    idle(() => {
      for (const path of COMMON) warm(Object.assign(document.createElement("a"), { href: BASE + path }));
      for (const href of FONT_SHEETS) {
        if (document.querySelector(`link[href="${href}"]`)) continue;
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = href;
        document.head.appendChild(link);
      }
    });
  if (document.readyState === "complete") start();
  else window.addEventListener("load", start, { once: true });
}
