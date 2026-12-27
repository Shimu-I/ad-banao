import type { ComponentProps } from "react";

import { cn } from "@/shared/lib/utils";

import { controlStyles, Field, type FieldTexts } from "./Field";

/** Props of {@link Select}: those of a `<select>`, plus its label, hint and error. */
export type SelectProps = ComponentProps<"select"> & FieldTexts;

/** A list to pick one value from, with its label. Its children are `<option>` elements; phones show their own picker. */
export function Select({ label, hint, error, id, className, "aria-describedby": describedBy, ...rest }: SelectProps) {
  return (
    <Field label={label} hint={hint} error={error} id={id} describedBy={describedBy}>
      {(control) => <select {...rest} {...control} className={cn(controlStyles, "cursor-pointer", className)} />}
    </Field>
  );
}
