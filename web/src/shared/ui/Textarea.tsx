import type { ComponentProps } from "react";

import { cn } from "@/shared/lib/utils";

import { controlStyles, Field, type FieldTexts } from "./Field";

/** Props of {@link Textarea}: those of a `<textarea>`, plus its label, hint and error. */
export type TextareaProps = ComponentProps<"textarea"> & FieldTexts;

/** A text box of several lines with its label; the person can make it taller. */
export function Textarea({
  label,
  hint,
  error,
  id,
  className,
  "aria-describedby": describedBy,
  ...rest
}: TextareaProps) {
  return (
    <Field label={label} hint={hint} error={error} id={id} describedBy={describedBy}>
      {(control) => <textarea {...rest} {...control} className={cn(controlStyles, "min-h-28 resize-y", className)} />}
    </Field>
  );
}
