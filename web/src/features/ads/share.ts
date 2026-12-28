import { saveFile } from "@/shared/lib/saveFile";

/**
 * How sharing ended:
 * - `shared` or `dismissed`: the person used or closed the device's share window;
 * - `blocked`: the browser wants a fresh click before it opens that window;
 * - `copied`: there is no such window here, so the picture was saved and the text copied;
 * - `saved`: the picture was saved, but the text could not be copied.
 */
export type ShareOutcome = "shared" | "dismissed" | "blocked" | "copied" | "saved";

/** Puts a text on the clipboard; false when the browser does not allow it. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false; // also when the page is not on https and there is no clipboard
  }
}

/** Saves the picture and copies the text, for browsers that cannot share files. */
export async function saveAndCopy(picture: File, text: string): Promise<ShareOutcome> {
  saveFile(picture, picture.name);
  return (await copyText(text)) ? "copied" : "saved";
}

/** Opens the device's share window with the picture and the text; without one, saves and copies them. */
export async function share(picture: File, text: string): Promise<ShareOutcome> {
  const content = { files: [picture], text };
  if (!("canShare" in navigator) || !navigator.canShare(content)) return saveAndCopy(picture, text);
  try {
    await navigator.share(content);
    return "shared";
  } catch (error) {
    const reason = error instanceof DOMException ? error.name : "";
    if (reason === "AbortError") return "dismissed";
    if (reason === "NotAllowedError") return "blocked";
    return saveAndCopy(picture, text);
  }
}
