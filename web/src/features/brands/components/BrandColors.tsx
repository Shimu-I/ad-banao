import { useController, useFormContext } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Notice } from "@/shared/ui";

import { type Brand, useLogoColors } from "../api";
import { type BrandFormInput, MAX_PALETTE } from "../schemas";
import { ColorsInput } from "./ColorsInput";

/** Props of {@link BrandColors}. */
export interface BrandColorsProps {
  /** The brand being changed; null for a new one. */
  brand: Brand | null;
  /** The logo that was just chosen, if any. */
  logo: File | null;
}

/** The colours in the brand form: picked one by one, or taken from the logo. */
export function BrandColors({ brand, logo }: BrandColorsProps) {
  const { t } = useTranslation();
  const { control } = useFormContext<BrandFormInput>();
  const main = useController({ control, name: "primary_colors" }).field;
  const others = useController({ control, name: "secondary_colors" }).field;
  const find = useLogoColors(brand);
  const problem = useErrorText();
  const room = main.value.length + others.value.length < MAX_PALETTE;
  return (
    <>
      <ColorsInput
        label={t("brands.primary")}
        addLabel={t("brands.addPrimary")}
        value={main.value}
        room={room}
        onChange={main.onChange}
      />
      <ColorsInput
        label={t("brands.secondary")}
        addLabel={t("brands.addSecondary")}
        value={others.value}
        room={room}
        onChange={others.onChange}
      />
      <p className="text-caption text-fg-soft">{t("brands.colorsHint")}</p>
      {logo || brand?.logo_path ? (
        <div className="flex flex-col items-start gap-1.5">
          <Button
            variant="secondary"
            loading={find.isPending}
            data-testid="logo-colors"
            onClick={() => {
              find.mutate(logo, {
                onSuccess: ([first, ...rest]) => {
                  if (!first) return;
                  main.onChange([first]);
                  others.onChange(rest);
                },
              });
            }}
          >
            {t("brands.fromLogo")}
          </Button>
          <p className="text-caption text-fg-soft">{t("brands.fromLogoHint")}</p>
        </div>
      ) : null}
      <Notice tone="error">{find.data?.length === 0 ? t("brands.noLogoColors") : problem(find.error)}</Notice>
    </>
  );
}
