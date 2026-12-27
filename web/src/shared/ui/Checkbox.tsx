import type { ComponentProps } from "react";

import { cn } from "@/shared/lib/utils";

import { FieldNotes, useControl, type FieldTexts } from "./Field";

/** Props of {@link Checkbox}: those of an `<input>`, plus its label, hint and error. */
export type CheckboxProps = Omit<ComponentProps<"input">, "type"> & FieldTexts;

/** A tick box with its label beside it. A click anywhere on the label ticks it. */
export function Checkbox({
  label,
  hint,
  error,
  id,
  className,
  "aria-describedby": describedBy,
  ...rest
}: CheckboxProps) {
  const { control, hintId, errorId } = useControl({ id, describedBy, hint, error });
  return (
    <div className="flex flex-col gap-1 font-sans">
      <label htmlFor={control.id} className="flex min-h-touch cursor-pointer items-center gap-3 text-body text-fg">
        <input
          {...rest}
          {...control}
          type="checkbox"
          className={cn(
            "size-5 shrink-0 cursor-pointer accent-brand focus-visible:outline-3 focus-visible:outline-offset-2",
            "focus-visible:outline-focus disabled:cursor-not-allowed disabled:opacity-60",
            className,
          )}
        />
        <span>{label}</span>
      </label>
      <FieldNotes hint={hint} hintId={hintId} error={error} errorId={errorId} />
    </div>
  );
}
