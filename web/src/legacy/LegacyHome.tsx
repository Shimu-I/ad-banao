import { useEffect } from "react";

import { runLegacyHome } from "./home";
import html from "./home.html?raw";
import "./home.css";
import "./compat.css";
import { usePageKind } from "@/lib/usePageKind";

let started = false;

/** Loads the sign-in helper the old pages use (served by the API at /auth/auth.js). */
function loadAuthHelper(): Promise<void> {
  return new Promise((resolve) => {
    const s = document.createElement("script");
    s.src = "/auth/auth.js";
    s.onload = () => resolve();
    s.onerror = () => resolve();
    document.head.appendChild(s);
  });
}

/**
 * The home page, identical to the old one: same markup, same styles, same behaviour.
 * The markup is rendered once and the old script drives it. Each part is rewritten as a
 * normal React component later; until then this keeps the page pixel for pixel the same.
 */
export function LegacyHome() {
  usePageKind("legacy");
  useEffect(() => {
    if (started) return;
    started = true;
    void loadAuthHelper().then(runLegacyHome);
  }, []);
  return <div style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: html }} />;
}
