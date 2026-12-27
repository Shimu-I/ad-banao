import { CircleAlert } from "lucide-react";
import { useId, type ReactNode } from "react";

/** The texts every form control takes. */
export interface FieldTexts {
  /** The name of the control, always visible. */
  label: ReactNode;
  /** Help that stays visible while the person types. */
  hint?: ReactNode;
  /** What is wrong and how to put it right; marks the control as invalid. */
  error?: ReactNode;
}

/** What {@link Field} hands to the control, so that screen readers read the texts with it. */
export interface ControlProps {
  id: string;
  "aria-invalid": true | undefined;
  "aria-describedby": string | undefined;
}

interface FieldProps extends FieldTexts {
  id?: string;
  describedBy?: string;
  children: (control: ControlProps) => ReactNode;
}

/** The look shared by text boxes and select lists. The text is 16 px: iPhones zoom in on anything smaller. */
export const controlStyles = [
  "min-h-touch w-full rounded-control border border-control bg-field px-3 py-2 font-sans text-body text-fg",
  "placeholder:text-fg-soft aria-invalid:border-error-fg disabled:cursor-not-allowed disabled:opacity-60",
  "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus",
].join(" ");

/** The ids that tie a control to its hint and error. */
export function useControl({ id, describedBy, hint, error }: Omit<FieldProps, "label" | "children">) {
  const generated = useId();
  const controlId = id ?? generated;
  const hintId = hint ? `${controlId}-hint` : undefined;
  const errorId = error ? `${controlId}-error` : undefined;
  const control: ControlProps = {
    id: controlId,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": [describedBy, errorId, hintId].filter(Boolean).join(" ") || undefined,
  };
  return { control, hintId, errorId };
}

/** The hint and the error under a control. */
export function FieldNotes({
  hint,
  hintId,
  error,
  errorId,
}: Omit<FieldTexts, "label"> & Record<"hintId" | "errorId", string | undefined>) {
  return (
    <>
      {hint ? (
        <p id={hintId} className="text-caption text-fg-soft">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="flex items-start gap-1.5 text-caption font-medium text-error-fg">
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          <span>{error}</span>
        </p>
      ) : null}
    </>
  );
}

/** A label above a control, with its hint and error below. */
export function Field({ label, hint, error, id, describedBy, children }: FieldProps) {
  const { control, hintId, errorId } = useControl({ id, describedBy, hint, error });
  return (
    <div className="flex flex-col gap-1.5 font-sans">
      <label htmlFor={control.id} className="text-body font-medium text-fg">
        {label}
      </label>
      {children(control)}
      <FieldNotes hint={hint} hintId={hintId} error={error} errorId={errorId} />
    </div>
  );
}
