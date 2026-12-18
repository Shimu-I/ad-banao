import { useEffect } from "react";

import "./compat.css";
import "./scale.css";
import { usePageKind } from "@/lib/usePageKind";

export interface LegacyPageProps {
  name: string;
  title: string;
  html: string;
  css: string;
  run: () => void;
  fonts?: string[];
  /** The old page used the Tailwind 3 play script. It is loaded the same way, until the page is rewritten. */
  tailwind?: boolean;
  bodyClass?: string;
  bodyStyle?: string;
  htmlAttrs?: Record<string, string>;
}

const scripts = new Map<string, Promise<void>>();
const started = new Set<string>();

/** Loads a script once and resolves when it is ready (also when it fails, so the page still runs). */
function loadScript(src: string): Promise<void> {
  let p = scripts.get(src);
  if (!p) {
    p = new Promise<void>((resolve) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = () => resolve();
      s.onerror = () => resolve();
      document.head.appendChild(s);
    });
    scripts.set(src, p);
  }
  return p;
}

/**
 * One of the old pages inside React: same markup, same styles, same behaviour.
 * Each piece is rewritten as a normal React component later. Moving between these pages is a
 * normal page load, so the old script can start from a clean page every time.
 */
export function LegacyPage({ name, title, html, css, run, fonts = [], tailwind, bodyClass = "", bodyStyle = "", htmlAttrs = {} }: LegacyPageProps) {
  usePageKind("legacy");
  useEffect(() => {
    const undo: Array<() => void> = [];

    const prevTitle = document.title;
    document.title = title;
    undo.push(() => (document.title = prevTitle));

    for (const href of fonts) {
      const l = document.createElement("link");
      l.rel = "stylesheet";
      l.href = href;
      document.head.appendChild(l);
      undo.push(() => l.remove());
    }
    const style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);
    undo.push(() => style.remove());

    const prevClass = document.body.className;
    const prevStyle = document.body.getAttribute("style");
    document.body.className = bodyClass;
    if (bodyStyle) document.body.setAttribute("style", bodyStyle);
    undo.push(() => {
      document.body.className = prevClass;
      if (prevStyle === null) document.body.removeAttribute("style");
      else document.body.setAttribute("style", prevStyle);
    });

    for (const [k, v] of Object.entries(htmlAttrs)) document.documentElement.setAttribute(k, v);

    let cancelled = false;
    void (async () => {
      if (tailwind) await loadScript("https://cdn.tailwindcss.com/3.4.17");
      await loadScript("/auth/auth.js");
      if (cancelled || started.has(name)) return;
      started.add(name);
      run();
    })();

    return () => {
      cancelled = true;
      undo.forEach((f) => f());
    };
  }, []);

  return <div style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: html }} />;
}
