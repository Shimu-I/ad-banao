import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { useSaveProblem } from "@/shared/lib/useSaveProblem";
import { FormSheet, Input, PictureInput, Textarea, useToast } from "@/shared/ui";

import { type Brand, logoUrl, useSaveBrand } from "../api";
import { brandBody, brandForm, brandSchema } from "../schemas";
import { ColorsInput } from "./ColorsInput";

/** Props of {@link BrandSheet}. */
export interface BrandSheetProps {
  /** The brand to change; null to make a new one. */
  brand: Brand | null;
  onClose: () => void;
}

/** The form of a brand: name, logo, colours and how it speaks. */
export function BrandSheet({ brand, onClose }: BrandSheetProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const save = useSaveBrand(brand);
  const problem = useSaveProblem("brands.etaken");
  const [logo, setLogo] = useState<File | null>(null);
  const { register, control, handleSubmit, formState } = useForm({
    resolver: zodResolver(brandSchema),
    defaultValues: brandForm(brand),
  });
  const { errors } = formState;

  const submit = handleSubmit((form) => {
    save.mutate(
      { body: brandBody(form), picture: logo },
      {
        onSuccess: (remarks) => {
          toast(t("list.saved", { name: form.name }), "success");
          for (const { message } of remarks) toast(message);
          onClose();
        },
      },
    );
  });

  return (
    <FormSheet
      title={brand ? t("brands.edit") : t("brands.add")}
      onSubmit={(event) => void submit(event)}
      onClose={onClose}
      saving={save.isPending}
      problem={problem(save.error)}
    >
      <Input
        label={t("brands.name")}
        autoComplete="organization"
        error={errors.name?.message && t(errors.name.message)}
        data-testid="field-name"
        {...register("name")}
      />
      <PictureInput
        label={t("brands.logo")}
        hint={t("brands.logoHint")}
        saved={brand && logoUrl(brand)}
        onPick={setLogo}
        data-testid="field-picture"
      />
      <Controller
        control={control}
        name="primary_colors"
        render={({ field: { value, onChange } }) => (
          <ColorsInput
            label={t("brands.primary")}
            addLabel={t("brands.addPrimary")}
            value={value}
            onChange={onChange}
          />
        )}
      />
      <Controller
        control={control}
        name="secondary_colors"
        render={({ field: { value, onChange } }) => (
          <ColorsInput
            label={t("brands.secondary")}
            addLabel={t("brands.addSecondary")}
            value={value}
            onChange={onChange}
          />
        )}
      />
      <Textarea
        label={t("brands.tone")}
        hint={t("brands.toneHint")}
        error={errors.tone_notes?.message && t(errors.tone_notes.message)}
        {...register("tone_notes")}
      />
    </FormSheet>
  );
}
