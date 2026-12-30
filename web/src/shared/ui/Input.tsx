import type { ComponentProps } from "react";

import { cn } from "@/shared/lib/utils";

import { controlStyles, Field, type FieldTexts } from "./Field";

/** Props of {@link Input}: those of a `<input>`, plus its label, hint and error. */
export type InputProps = ComponentProps<"input"> & FieldTexts;

/** A one-line text box with its label. It takes a `ref`, so `{...register("name")}` of React Hook Form works on it. */
export function Input({ label, hint, error, id, className, "aria-describedby": describedBy, ...rest }: InputProps) {
  return (
    <Field label={label} hint={hint} error={error} id={id} describedBy={describedBy}>
      {(control) => <input {...rest} {...control} className={cn(controlStyles, className)} />}
    </Field>
  );
}
