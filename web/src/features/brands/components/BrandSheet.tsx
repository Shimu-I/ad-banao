import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { FormProvider, useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { PictureError } from "@/shared/api/collection";
import { refusedFields } from "@/shared/api/errorSentence";
import { useSaveProblem } from "@/shared/lib/useSaveProblem";
import { FormSheet, Input, PictureInput, useToast } from "@/shared/ui";

import { type Brand, logoUrl, useSaveBrand } from "../api";
import { brandBody, brandForm, brandSchema } from "../schemas";
import { BrandColors } from "./BrandColors";
import { BrandProfileFields } from "./BrandProfileFields";

/** Props of {@link BrandSheet}. */
export interface BrandSheetProps {
  /** The brand to change; null to make a new one. */
  brand: Brand | null;
  onClose: () => void;
}

/** The form of a brand: name, logo, colours and its profile. */
export function BrandSheet({ brand, onClose }: BrandSheetProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const save = useSaveBrand(brand);
  const problem = useSaveProblem("brands.etaken");
  const [logo, setLogo] = useState<File | null>(null);
  const [saved, setSaved] = useState(() => brandForm(brand));
  const form = useForm({ resolver: zodResolver(brandSchema), defaultValues: brandForm(brand) });
  const nameError = form.formState.errors.name?.message;

  const submit = form.handleSubmit((filled) => {
    save.mutate(
      { body: brandBody(filled, saved), picture: logo },
      {
        onSuccess: (remarks) => {
          toast(t("list.saved", { name: filled.name }), "success");
          for (const { message } of remarks) toast(message);
          onClose();
        },
        onError: (error) => {
          if (error instanceof PictureError) setSaved(filled); // only the logo was refused
          // The server knows every way to write a number, so it is the one to refuse one.
          if (refusedFields(error).includes("whatsapp"))
            form.setError("whatsapp", { message: "brands.ewhatsapp" }, { shouldFocus: true });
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
      problem={refusedFields(save.error).includes("whatsapp") ? "" : problem(save.error)}
    >
      <FormProvider {...form}>
        <Input
          label={t("brands.name")}
          autoComplete="organization"
          error={nameError && t(nameError)}
          data-testid="field-name"
          {...form.register("name")}
        />
        <PictureInput
          label={t("brands.logo")}
          hint={t("brands.logoHint")}
          saved={brand && logoUrl(brand)}
          onPick={setLogo}
          data-testid="field-picture"
        />
        <BrandColors brand={brand} logo={logo} />
        <BrandProfileFields />
      </FormProvider>
    </FormSheet>
  );
}
