import { useId } from "react";
import { useController, useFormContext } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { Checkbox } from "@/shared/ui";

import { type BrandFormInput, MAX_TRAITS, TRAITS } from "../schemas";

/** The words for a brand's character: up to three. When they are chosen, the others wait until one is taken back. */
export function TraitsInput() {
  const { t } = useTranslation();
  const hint = useId();
  const { control } = useFormContext<BrandFormInput>();
  const { value: chosen = [], onChange } = useController({ control, name: "traits" }).field;
  return (
    <fieldset aria-describedby={hint}>
      <legend className="font-medium">{t("brands.traits")}</legend>
      <p id={hint} className="text-caption text-fg-soft">
        {t("brands.traitsHint")}
      </p>
      <div className="grid grid-cols-2 gap-x-4">
        {TRAITS.map((trait) => {
          const checked = chosen.includes(trait);
          return (
            <Checkbox
              key={trait}
              label={t(`brands.trait.${trait}`)}
              checked={checked}
              disabled={!checked && chosen.length >= MAX_TRAITS}
              onChange={() => {
                onChange(TRAITS.filter((one) => (one === trait ? !checked : chosen.includes(one))));
              }}
            />
          );
        })}
      </div>
    </fieldset>
  );
}
