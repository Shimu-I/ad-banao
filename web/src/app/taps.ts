const TAKES_FOCUS = "a, button, input, select, textarea, [tabindex]";

/**
 * Keep a tap that comes while a page change is animated. The browser then shows pictures of the pages and gives every
 * tap to the root element, so that a button pressed at once would do nothing. The animation ends and the tap is passed on
 * to what lies under it. Browsers that do not tell about the animation keep their own behaviour.
 */
export function installTaps(): void {
  document.addEventListener("click", (event) => {
    const { activeViewTransition: change } = document as Document & { activeViewTransition?: ViewTransition | null };
    if (!change || event.target !== document.documentElement) return;
    const { clientX, clientY } = event;
    change.skipTransition();
    void change.finished.then(() => {
      const under = document.elementFromPoint(clientX, clientY);
      if (!under || under === document.documentElement) return;
      const field = under.closest(TAKES_FOCUS);
      if (field instanceof HTMLElement) field.focus();
      under.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, clientX, clientY }));
    });
  });
}
