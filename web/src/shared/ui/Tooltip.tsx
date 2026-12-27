import { useId, useState, type KeyboardEvent, type ReactNode } from "react";

/** What {@link Tooltip} hands to the element it explains. */
export interface TooltipTrigger {
  "aria-describedby": string | undefined;
  onFocus: () => void;
  onBlur: () => void;
  onKeyDown: (event: KeyboardEvent) => void;
}

/** Props of {@link Tooltip}. */
export interface TooltipProps {
  /** A few words. Never the only place for something the person needs: a touch screen has no pointer to rest. */
  text: string;
  /** Draws the button or link, with the given props spread on it. */
  children: (trigger: TooltipTrigger) => ReactNode;
}

/** A short explanation shown while the pointer or the keyboard focus is on a button or link. Escape hides it. */
export function Tooltip({ text, children }: TooltipProps) {
  const id = useId();
  const [shown, setShown] = useState(false);
  const show = () => {
    setShown(true);
  };
  const hide = () => {
    setShown(false);
  };
  return (
    <span className="relative inline-flex" onPointerEnter={show} onPointerLeave={hide}>
      {children({
        "aria-describedby": shown ? id : undefined,
        onFocus: show,
        onBlur: hide,
        onKeyDown: (event) => {
          if (event.key !== "Escape" || !shown) return;
          event.preventDefault(); // the first Escape hides the text, not the dialog around it
          hide();
        },
      })}
      {shown ? (
        // The padding joins it to the button, so the pointer can move onto the text without losing it.
        <span className="absolute bottom-full left-1/2 z-40 w-max max-w-56 -translate-x-1/2 pb-2">
          <span
            id={id}
            role="tooltip"
            className="block rounded-control bg-fg px-3 py-1.5 font-sans text-caption text-canvas shadow-raised"
          >
            {text}
          </span>
        </span>
      ) : null}
    </span>
  );
}
