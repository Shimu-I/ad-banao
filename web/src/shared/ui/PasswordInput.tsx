import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

import { controlStyles, Field } from "./Field";
import { IconButton } from "./IconButton";
import type { InputProps } from "./Input";

/** A password box with its label and a button that shows what was typed. */
export function PasswordInput({
  label,
  hint,
  error,
  id,
  className,
  "aria-describedby": describedBy,
  ...rest
}: Omit<InputProps, "type">) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  return (
    <Field label={label} hint={hint} error={error} id={id} describedBy={describedBy}>
      {(control) => (
        <div className="relative">
          <input
            {...rest}
            {...control}
            type={shown ? "text" : "password"}
            className={cn(controlStyles, "pr-12", className)}
          />
          <IconButton
            label={t(shown ? "ui.hidePassword" : "ui.showPassword")}
            aria-controls={control.id}
            icon={shown ? EyeOff : Eye}
            className="absolute top-0 right-0"
            onClick={() => {
              setShown(!shown);
            }}
          />
        </div>
      )}
    </Field>
  );
}
