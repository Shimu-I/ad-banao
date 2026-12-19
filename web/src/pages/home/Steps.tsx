type T = (k: string) => string;
const STEPS: Array<[number, string]> = [
  [1, "#i-cube"],
  [2, "#i-sparkle"],
  [3, "#i-search"],
  [4, "#i-checkc"],
];

/**
 * "A simple workflow": the four steps, lit up as the visitor goes through the sample ad above (stage is the current
 * step, counted from 0). tourAt highlights one step during "See How It Works".
 */
export function Steps({
  t,
  stage,
  tourAt,
  onPick,
}: {
  t: T;
  stage: number;
  tourAt: number | null;
  onPick: (n: number) => void;
}) {
  return (
    <ol className="steps" id="steps">
      {" "}
      {STEPS.map(([n, icon], i) => (
        <StepItem key={n} last={i === STEPS.length - 1}>
          <li>
            {" "}
            <button
              type="button"
              className={tourAt === i ? "step is-tour" : "step"}
              data-step={n}
              data-state={i < stage ? "done" : i === stage ? "current" : "idle"}
              onClick={() => onPick(n)}
            >
              {" "}
              <span className="step-ic">
                <svg aria-hidden="true">
                  <use href={icon} />
                </svg>
                <span className="done-dot">
                  <svg aria-hidden="true">
                    <use href="#i-check" />
                  </svg>
                </span>
              </span>{" "}
              <h3>{t(`s${n}.t`)}</h3> <p>{t(`s${n}.d`)}</p>{" "}
            </button>{" "}
          </li>{" "}
        </StepItem>
      ))}
    </ol>
  );
}

/** A step followed by the arrow to the next one. */
function StepItem({ children, last }: { children: React.ReactNode; last: boolean }) {
  return (
    <>
      {children}
      {!last && (
        <>
          <li className="arr" aria-hidden="true">
            {" "}
            <svg>
              <use href="#i-arrow-thin" />
            </svg>{" "}
          </li>{" "}
        </>
      )}
    </>
  );
}
