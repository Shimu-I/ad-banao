import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

import "@/shared/i18n";

// jsdom has no modal dialogs. These stand-ins open and close one and send the late `close` event; keeping the focus
// inside, Escape and the click outside are the browser's work.
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  if (!this.open) return;
  this.open = false;
  queueMicrotask(() => this.dispatchEvent(new Event("close")));
};

afterEach(() => {
  cleanup();
  localStorage.clear();
});
