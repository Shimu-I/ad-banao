import { useEffect, useRef, type RefObject } from "react";

/** Whether the person asked the system for less motion. */
export const prefersLessMotion = (): boolean => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Scrolls to a part of the page, without the glide when the person asked for less motion. */
export function scrollTo(element: Element | null, block: ScrollLogicalPosition = "start"): void {
  element?.scrollIntoView({ behavior: prefersLessMotion() ? "auto" : "smooth", block });
}

/**
 * Lets a part of the page rise in once, when it first scrolls into view. Its `data-reveal` is "waiting" until then and
 * "shown" afterwards, for the styles; it has none, and the part simply shows, when the person asked for less motion.
 *
 * @param threshold - How much of the part has to be in view, from 0 to 1.
 * @returns The ref to put on the part.
 */
export function useReveal<T extends HTMLElement>(threshold: number): RefObject<T | null> {
  const ref = useRef<T>(null);
  useEffect(() => {
    const element = ref.current;
    if (!element || prefersLessMotion()) return;
    element.dataset.reveal = "waiting";
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        element.dataset.reveal = "shown";
        observer.disconnect();
      },
      { threshold },
    );
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, [threshold]);
  return ref;
}

/** Turns an element once around its upright axis, half a second after it first comes into view. */
export function useTurnOnce<T extends HTMLElement>(): RefObject<T | null> {
  const ref = useRef<T>(null);
  useEffect(() => {
    const element = ref.current;
    if (!element || prefersLessMotion()) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        observer.disconnect();
        timer = setTimeout(() => {
          const turn = (degrees: number) => ({ transform: `perspective(1600px) rotateY(${String(degrees)}deg)` });
          element.animate([turn(0), turn(360)], { duration: 1400, easing: "ease-in-out" });
        }, 500);
      },
      { threshold: 0.2 },
    );
    observer.observe(element);
    return () => {
      observer.disconnect();
      clearTimeout(timer);
    };
  }, []);
  return ref;
}
