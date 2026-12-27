import { useEffect, useEffectEvent, useRef, useState } from "react";

const STEPS: Array<[string, string, string[]]> = [
  ["Add your product", "Photo, name, price.", []],
  ["AI writes the words", "Press Create my ad.", []],
  ["Edit", "Drag, click text, undo.", ["M4 20h4L19 9l-4-4L4 16z", "M13.5 6.5l4 4"]],
  ["Approve and download", "Your final picture.", ["M12 4v11", "M7 11l5 5 5-5", "M5 20h14"]],
];

/** The step icons, drawn as the old page drew them. */
function StepIcon({ i }: { i: number }) {
  const props = { viewBox: "0 0 24 24", className: "gd-ic", "aria-hidden": true as const };
  if (i === 0)
    return (
      <svg {...props}>
        <rect x="3" y="5" width="18" height="14" rx="2" />
        <circle cx="9" cy="11" r="2" />
        <path d="M21 16l-5-5-8 8" />
      </svg>
    );
  if (i === 1)
    return (
      <svg {...props}>
        <path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z" />
        <path d="M19 15l.7 1.8 1.8.7-1.8.7L19 20l-.7-1.8-1.8-.7 1.8-.7z" />
      </svg>
    );
  return (
    <svg {...props}>
      {STEPS[i][2].map((d) => (
        <path d={d} key={d} />
      ))}
    </svg>
  );
}

export interface CreateGuideProps {
  open: boolean;
  /** never: the person ticked "Don't show this again". */
  onClose: (never: boolean) => void;
  /** Whether the box starts ticked (they asked before not to see it). */
  startHidden: boolean;
}

/** "How to start": four steps, shown on a first visit and from the "How it works" button. Esc or a click outside closes it. */
export function CreateGuide({ open, ...guide }: CreateGuideProps) {
  return open ? <GuideDialog {...guide} /> : null;
}

function GuideDialog({ onClose, startHidden }: Omit<CreateGuideProps, "open">) {
  const [never, setNever] = useState(startHidden);
  const back = useRef<HTMLDivElement>(null);
  const close = useEffectEvent(() => {
    onClose(never);
  });

  useEffect(() => {
    const before = document.activeElement;
    document.getElementById("gdGo")?.focus();
    return () => {
      if (before instanceof HTMLElement && before.isConnected) before.focus();
    };
  }, []);

  useEffect(() => {
    const outside = (event: MouseEvent) => {
      if (event.target === back.current) close();
    };
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        close();
      }
      if (event.key === "Tab") keepInside(event, back.current);
    };
    document.addEventListener("click", outside);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("click", outside);
      document.removeEventListener("keydown", key);
    };
  }, []);

  return (
    <div className="gd-back" id="guide" ref={back}>
      <div className="gd-dlg" role="dialog" aria-modal="true" aria-labelledby="gdT">
        <h2 id="gdT">How to start</h2>
        <p className="gd-sub">Your ad is saved as a draft.</p>
        <ol className="gd-list">
          {STEPS.map(([title, text], i) => (
            <li key={title}>
              <StepIcon i={i} />
              <div>
                <b>{title}</b>
                <span className="t">{text}</span>
              </div>
            </li>
          ))}
        </ol>
        <div className="gd-foot">
          <label className="gd-chk">
            <input
              type="checkbox"
              id="gdNever"
              checked={never}
              onChange={(e) => {
                setNever(e.target.checked);
              }}
            />
            <span>Don’t show this again</span>
          </label>
          <div className="gd-btns">
            <button
              className="btn-line"
              type="button"
              data-testid="guide-skip"
              onClick={() => {
                onClose(never);
              }}
            >
              Skip
            </button>
            <button
              className="btn"
              type="button"
              id="gdGo"
              onClick={() => {
                onClose(never);
              }}
            >
              Start
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Tab goes round inside the box: from its last button to the first, and back. */
function keepInside(event: KeyboardEvent, box: HTMLElement | null) {
  const stops = box?.querySelectorAll<HTMLElement>("button, input");
  if (!stops?.length) return;
  const [from, to] = event.shiftKey ? [stops[0], stops[stops.length - 1]] : [stops[stops.length - 1], stops[0]];
  if (document.activeElement !== from) return;
  event.preventDefault();
  to.focus();
}
