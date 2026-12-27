/** The two looks of the app; `data-theme` on <html> carries the current one. */
export type Theme = "light" | "dark";

const STORAGE_KEY = "adbanao-theme"; // same key as the old pages and the script in index.html

/** The look on screen now. */
export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

/** Changes the look and remembers it for the next visit. */
export function setTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // storage can be blocked (private windows); the choice then lasts until the page closes
  }
}
