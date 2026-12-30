/**
 * Moving between pages without a full reload.
 *
 * The router is registered once at start-up (main.tsx). Until then, and in tests, `go` falls back to a normal
 * page load, so a page can call it anywhere without importing the router (which would import the page back).
 */
type Go = (to: string) => void;

let goImpl: Go | null = null;

export function registerNavigator(fn: Go): void {
  goImpl = fn;
}

/** Open an address of this app (such as "/create?ad=3" or "/#signin") without reloading the page. */
export function go(to: string): void {
  if (goImpl) goImpl(to);
  else window.location.href = to;
}

const WARMED = new Set<string>();

/** Marker for a link to the page already open: nothing to load, the click just goes back to the top. */
export const SAME_PAGE = "";

function isSamePage(url: URL): boolean {
  const here = window.location;
  return url.pathname.replace(/\/$/, "") === here.pathname.replace(/\/$/, "") && url.search === here.search;
}

/** A link a person is about to use: true when it leads to another page of this app and no key or button changes that. */
export function appLinkTarget(a: HTMLAnchorElement | null, e?: MouseEvent): string | null {
  if (!a || a.target === "_blank" || a.hasAttribute("download")) return null;
  if (e && (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey)) return null;
  const raw = a.getAttribute("href");
  if (!raw || raw.startsWith("#")) return null;
  let url: URL;
  try {
    url = new URL(a.href, window.location.href);
  } catch {
    return null;
  }
  // The API and files made in the browser (blob:) share the origin of the app but are not pages of it.
  if (url.origin !== window.location.origin || !/^https?:$/.test(url.protocol) || url.pathname.startsWith("/api/"))
    return null;
  // A hash link on the open page: the browser scrolls (or the Home page opens its sign-in screen) by itself.
  if (isSamePage(url)) return url.hash ? null : SAME_PAGE;
  return url.pathname + url.search + url.hash;
}

export function warmOnce(key: string, fn: () => void): void {
  if (WARMED.has(key)) return;
  WARMED.add(key);
  fn();
}
