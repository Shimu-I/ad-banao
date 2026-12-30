import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

/**
 * The names of our own type sizes in shared/ui/tokens.css. tailwind-merge has to know them: it would take `text-body`
 * for a colour and drop it next to `text-fg`.
 */
export const TEXT_SIZES = ["caption", "body", "lead", "heading", "title", "display"];

const twMerge = extendTailwindMerge({
  extend: {
    theme: { text: TEXT_SIZES, radius: ["control", "card"], shadow: ["raised"], spacing: ["touch"] },
  },
});

/** Join class names; later Tailwind classes win over earlier conflicting ones. */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
