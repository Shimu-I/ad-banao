import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import type { Brand } from "@/features/brands";
import { refusedFields } from "@/shared/api/errorSentence";
import { CURRENCIES } from "@/shared/lib/money";
import { PHOTO_WORDS } from "@/shared/lib/photoWords";
import { useSaveProblem } from "@/shared/lib/useSaveProblem";
import { FormSheet, Input, PictureInput, Select, Textarea, useToast } from "@/shared/ui";

import { photoUrl, type Product, useSaveProduct } from "../api";
import { productBody, type ProductForm, productForm, productSchema } from "../schemas";

/** Props of {@link ProductSheet}. */
export interface ProductSheetProps {
  /** The product to change; null to make a new one. */
  product: Product | null;
  /** The brands a new product can belong to. */
  brands: Brand[];
  onClose: () => void;
}

/** The form of a product: its photo and the facts an ad may use. */
export function ProductSheet({ product, brands, onClose }: ProductSheetProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const save = useSaveProduct(product);
  const problem = useSaveProblem("products.etaken", PHOTO_WORDS);
  const [photo, setPhoto] = useState<File | null>(null);
  const { register, handleSubmit, formState, setError } = useForm({
    resolver: zodResolver(productSchema),
    defaultValues: productForm(product, brands.length === 1 ? brands[0].id : undefined),
  });
  const errorOf = (field: keyof ProductForm) => {
    const key = formState.errors[field]?.message;
    return key && t(key);
  };

  const submit = handleSubmit((form) => {
    save.mutate(
      { body: { brandId: Number(form.brand_id), fields: productBody(form) }, picture: photo },
      {
        onSuccess: (remarks) => {
          toast(t("list.saved", { name: form.name }), "success");
          for (const { code, message } of remarks) {
            const key = PHOTO_WORDS[code];
            toast(key ? t(key) : message);
          }
          onClose();
        },
        onError: (error) => {
          // Only the server knows every unit, so it is the one to refuse one.
          if (refusedFields(error).includes("unit"))
            setError("unit", { message: "products.eunit" }, { shouldFocus: true });
        },
      },
    );
  });

  return (
    <FormSheet
      title={product ? t("products.edit") : t("products.add")}
      description={t("products.formLede")}
      onSubmit={(event) => void submit(event)}
      onClose={onClose}
      saving={save.isPending}
      problem={refusedFields(save.error).includes("unit") ? "" : problem(save.error)}
    >
      {product ? null : (
        <Select
          label={t("products.brand")}
          error={errorOf("brand_id")}
          data-testid="field-brand"
          {...register("brand_id")}
        >
          <option value="">{t("products.chooseBrand")}</option>
          {brands.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </Select>
      )}
      <Input label={t("products.name")} error={errorOf("name")} data-testid="field-name" {...register("name")} />
      <PictureInput
        label={t("products.photo")}
        hint={t("products.photoHint")}
        saved={product && photoUrl(product)}
        onPick={setPhoto}
        data-testid="field-picture"
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label={t("products.price")}
          inputMode="decimal"
          placeholder="285"
          error={errorOf("price")}
          data-testid="field-price"
          {...register("price")}
        />
        <Select label={t("products.currency")} {...register("currency")}>
          {CURRENCIES.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </Select>
        <Input
          label={t("products.original")}
          hint={t("products.originalHint")}
          inputMode="decimal"
          error={errorOf("original_price")}
          {...register("original_price")}
        />
        <Input label={t("products.unit")} hint={t("products.unitHint")} error={errorOf("unit")} {...register("unit")} />
      </div>
      <Textarea label={t("products.description")} error={errorOf("description")} {...register("description")} />
      <Textarea
        label={t("products.features")}
        hint={t("products.onePerLine")}
        error={errorOf("key_features")}
        {...register("key_features")}
      />
      <Textarea
        label={t("products.claims")}
        hint={t("products.claimsHint")}
        error={errorOf("allowed_claims")}
        {...register("allowed_claims")}
      />
    </FormSheet>
  );
}
