import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { useTranslation } from "react-i18next";

import type { Product } from "@/features/products";
import { plainAmount } from "@/shared/lib/price";
import { useErrorText } from "@/shared/lib/useErrorText";
import { FormSheet, Input, Select, Textarea, useToast } from "@/shared/ui";

import { type Audience, type Brief, type BriefDraft, useSaveBrief } from "../api";
import {
  boxOf,
  briefBody,
  type BriefBox,
  briefForm,
  type BriefFormInput,
  briefSchema,
  draftValues,
  GOALS,
  LANGUAGES,
  OCCASIONS,
  pricesChanged,
  SEGMENTS,
  SIZES,
} from "../schemas";
import { BriefWords } from "./BriefWords";

/** Props of {@link BriefSheet}. */
export interface BriefSheetProps {
  /** The brief to change; null to make a new one. */
  brief: Brief | null;
  /** Every product, the archived ones too. */
  products: Product[];
  /** Every audience, the archived ones too. */
  audiences: Audience[];
  onClose: () => void;
}

/** The form of a brief: product, price and goal, and more for who wants to say more. */
export function BriefSheet({ brief, products, audiences, onClose }: BriefSheetProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const save = useSaveBrief(brief);
  const offered = products.filter((one) => !one.is_archived);
  const start = brief ? products.find(({ id }) => id === brief.product_id) : offered.length === 1 ? offered[0] : null;
  const { register, handleSubmit, formState, control, setValue, setFocus } = useForm({
    resolver: zodResolver(briefSchema(brief?.offer_ends_on ?? "")),
    defaultValues: briefForm(brief, start ?? null),
  });
  const now = useWatch({ control }) as BriefFormInput; // every box has a default, so none is missing
  /** What the server read from the seller's words. */
  const [draft, setDraft] = useState<{ values: Partial<BriefFormInput>; questions: BriefBox[] } | null>(null);

  const product = products.find(({ id }) => String(id) === now.product_id);
  const noPhoto = !brief && product?.image_path === null;
  const field = (name: BriefBox) => {
    const key = formState.errors[name]?.message;
    return { ...register(name), error: key && t(key), "data-testid": `field-${name}` };
  };
  const priceLabel = t("briefs.price", { currency: product?.currency ?? "BDT" });

  /** Whether the box still holds what was read from the words. */
  const isDrafted = (box: BriefBox) => draft?.values[box] !== undefined && draft.values[box] === now[box];
  const fill = (values: Partial<BriefFormInput>) => {
    for (const [box, value] of Object.entries(values))
      setValue(box as BriefBox, value, { shouldDirty: true, shouldValidate: formState.isSubmitted });
  };
  const pricesOf = (id: string) => {
    const chosen = products.find((one) => String(one.id) === id);
    return { price: plainAmount(chosen?.price), original_price: plainAmount(chosen?.original_price) };
  };
  const chooseProduct = (id: string) => {
    const { price, original_price } = pricesOf(id);
    // A price from the seller's words stays: it was written for this ad.
    fill({
      ...(isDrafted("price") ? {} : { price }),
      ...(isDrafted("original_price") ? {} : { original_price }),
    });
  };
  const takeDraft = (read: BriefDraft) => {
    const values = draftValues(read);
    const isNew = values.product_id !== undefined && values.product_id !== now.product_id;
    fill({ ...(isNew ? pricesOf(values.product_id ?? "") : {}), ...values });
    setDraft({ values, questions: read.questions.map(boxOf) });
  };

  const labels: Record<BriefBox, string> = {
    product_id: t("briefs.product"),
    price: priceLabel,
    original_price: t("products.original"),
    goal: t("briefs.goal"),
    buyers: t("briefs.buyers"),
    occasion: t("briefs.occasion"),
    offer_text: t("briefs.offer"),
    offer_ends_on: t("briefs.ends"),
    language: t("briefs.language"),
    size: t("briefs.size"),
    notes: t("briefs.notes"),
  };
  const segment = SEGMENTS.find((one) => one === now.buyers);
  const shown: Record<BriefBox, string | undefined> = {
    ...now,
    product_id: product?.name,
    goal: now.goal && t(`briefs.goal.${now.goal}`),
    buyers: segment ? t(`briefs.segment.${segment}`) : audiences.find(({ id }) => String(id) === now.buyers)?.name,
    occasion: now.occasion && t(`briefs.occasion.${now.occasion}`),
    language: now.language && LANGUAGES[now.language],
    size: now.size && t(`editor.format.${now.size}`),
  };
  const boxes = Object.keys(labels) as BriefBox[];

  const submit = handleSubmit((form) => {
    if (noPhoto || !product) {
      setFocus("product_id");
      return;
    }
    const prices = pricesChanged(form, product)
      ? { price: form.price, original_price: form.original_price || null }
      : null;
    save.mutate(
      { body: { productId: product.id, prices, fields: briefBody(form, brief) }, picture: null },
      {
        onSuccess: () => {
          toast(t("list.saved", { name: product.name }), "success");
          onClose();
        },
      },
    );
  });

  const productBox = register("product_id");
  const automatic = <option value="">{t("briefs.automatic")}</option>;
  return (
    <FormSheet
      title={brief ? t("briefs.edit") : t("briefs.add")}
      description={brief ? brief.product_name : t("briefs.formLede")}
      onSubmit={(event) => void submit(event)}
      onClose={onClose}
      saving={save.isPending}
      problem={errorText(save.error)}
    >
      {brief ? null : (
        <>
          <BriefWords
            productId={product?.id}
            chips={boxes
              .filter((box) => isDrafted(box) && shown[box])
              .map((box) => ({ box, text: `${labels[box]}: ${shown[box] ?? ""}` }))}
            questions={(draft?.questions ?? [])
              .filter((box) => !now[box])
              .map((box) => ({ box, text: t(`briefs.ask.${box}`) }))}
            onDraft={takeDraft}
            onGo={setFocus}
          />
          <Select
            label={labels.product_id}
            {...field("product_id")}
            error={noPhoto ? t("briefs.noPhoto") : field("product_id").error}
            onChange={(event) => {
              void productBox.onChange(event);
              chooseProduct(event.target.value);
            }}
          >
            <option value="">{t("briefs.chooseProduct")}</option>
            {offered.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </Select>
        </>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label={labels.price}
          hint={product && pricesChanged(now, product) ? t("briefs.priceHint") : undefined}
          inputMode="decimal"
          {...field("price")}
        />
        <Input
          label={labels.original_price}
          hint={t("products.originalHint")}
          inputMode="decimal"
          {...field("original_price")}
        />
      </div>
      <Select label={labels.goal} {...field("goal")}>
        <option value="">{t("briefs.chooseGoal")}</option>
        {GOALS.map((one) => (
          <option key={one} value={one}>
            {t(`briefs.goal.${one}`)}
          </option>
        ))}
      </Select>
      <section className="flex flex-col gap-4 border-t border-line pt-4">
        <div>
          <h3 className="font-semibold">{t("briefs.more")}</h3>
          <p className="text-caption text-fg-soft">{t("briefs.moreHint")}</p>
        </div>
        <Input label={labels.offer_text} hint={t("briefs.offerHint")} {...field("offer_text")} />
        <Input label={labels.offer_ends_on} type="date" {...field("offer_ends_on")} />
        <Select label={labels.buyers} {...field("buyers")}>
          {automatic}
          <optgroup label={t("briefs.groups")}>
            {SEGMENTS.map((one) => (
              <option key={one} value={one}>
                {t(`briefs.segment.${one}`)}
              </option>
            ))}
          </optgroup>
          <optgroup label={t("briefs.ownAudiences")}>
            {audiences
              .filter(({ id, is_archived }) => !is_archived || id === brief?.audience_id)
              .map(({ id, name }) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
          </optgroup>
        </Select>
        <Select label={labels.occasion} {...field("occasion")}>
          <option value="">{t("briefs.noOccasion")}</option>
          {OCCASIONS.map((one) => (
            <option key={one} value={one}>
              {t(`briefs.occasion.${one}`)}
            </option>
          ))}
        </Select>
        <Select label={labels.language} {...field("language")}>
          {brief ? null : automatic}
          {Object.entries(LANGUAGES).map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </Select>
        <Select label={labels.size} {...field("size")}>
          {brief ? null : automatic}
          {SIZES.map((one) => (
            <option key={one} value={one}>
              {t(`editor.format.${one}`)}
            </option>
          ))}
        </Select>
        <Textarea label={labels.notes} hint={t("briefs.notesHint")} {...field("notes")} />
      </section>
    </FormSheet>
  );
}
