import { useEffect, useRef, useState } from "react";

/**
 * A part of the home page that rises in once, when it first scrolls into view: returns the ref to put on it and
 * the class to add to it (" pre" while waiting, " in" once seen, "" when motion is reduced or not supported).
 */
export function useReveal<T extends Element>(threshold: number) {
  const ref = useRef<T>(null);
  const [reveal, setReveal] = useState("");
  useEffect(() => {
    const el = ref.current;
    if (!el || !("IntersectionObserver" in window) || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    setReveal(" pre");
    const io = new IntersectionObserver(
      (es) => {
        if (es.some((e) => e.isIntersecting)) {
          setReveal(" in");
          io.disconnect();
        }
      },
      { threshold },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [threshold]);
  return [ref, reveal] as const;
}
