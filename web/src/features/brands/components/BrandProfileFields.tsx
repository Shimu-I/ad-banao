import type { ReactNode } from "react";
import { useFormContext } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { Input, Select, Textarea } from "@/shared/ui";

import { type BrandFormInput, TYPE_PAIRS } from "../schemas";
import { TraitsInput } from "./TraitsInput";

/** The brand's profile in its form: character, look, words and contact. Nothing in it is required. */
export function BrandProfileFields() {
  const { t } = useTranslation();
  const { register, formState } = useFormContext<BrandFormInput>();
  const field = (name: keyof BrandFormInput) => {
    const key = formState.errors[name]?.message;
    return { ...register(name), error: key && t(key) };
  };
  return (
    <>
      <Part title={t("brands.character")}>
        <Textarea label={t("brands.vision")} hint={t("brands.visionHint")} {...field("vision")} />
        <TraitsInput />
        <Textarea label={t("brands.tone")} hint={t("brands.toneHint")} {...field("tone_notes")} />
        <Textarea label={t("brands.style")} hint={t("brands.styleHint")} {...field("style_text")} />
        <Select label={t("brands.pair")} {...field("type_pair")}>
          <option value="">{t("brands.pairAuto")}</option>
          {TYPE_PAIRS.map((pair) => (
            <option key={pair} value={pair}>
              {t(`brands.pair.${pair}`)}
            </option>
          ))}
        </Select>
      </Part>
      <Part title={t("brands.words")}>
        <Textarea label={t("brands.always")} hint={t("brands.alwaysHint")} {...field("words_always")} />
        <Textarea label={t("brands.never")} hint={t("brands.neverHint")} {...field("words_never")} />
      </Part>
      <Part title={t("brands.contact")}>
        <Input
          label={t("brands.whatsapp")}
          hint={t("brands.whatsappHint")}
          type="tel"
          autoComplete="tel"
          data-testid="field-whatsapp"
          {...field("whatsapp")}
        />
        <Input label={t("brands.page")} hint={t("brands.pageHint")} {...field("page_name")} />
        <Input label={t("brands.delivery")} hint={t("brands.deliveryHint")} {...field("delivery_area")} />
      </Part>
    </>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4 border-t border-line pt-4">
      <h3 className="font-semibold">{title}</h3>
      {children}
    </section>
  );
}
