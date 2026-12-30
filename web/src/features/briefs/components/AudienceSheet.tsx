import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { FormSheet, Input, Select, Textarea, useToast } from "@/shared/ui";

import { type Audience, useSaveAudience } from "../api";
import {
  audienceBody,
  type AudienceForm,
  audienceForm,
  audienceSchema,
  GENDERS,
  LANGUAGES,
  PLACES,
  READING_LEVELS,
  SPENDING,
} from "../schemas";

/** Props of {@link AudienceSheet}. */
export interface AudienceSheetProps {
  /** The audience to change; null to make a new one. */
  audience: Audience | null;
  onClose: () => void;
}

/** The form of an audience: who the buyers are and how they read. */
export function AudienceSheet({ audience, onClose }: AudienceSheetProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const save = useSaveAudience(audience);
  const errorText = useErrorText({ 409: "audiences.etaken" });
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(audienceSchema),
    defaultValues: audienceForm(audience),
  });
  const field = (name: keyof AudienceForm) => {
    const key = formState.errors[name]?.message;
    return { ...register(name), error: key && t(key) };
  };

  const submit = handleSubmit((form) => {
    save.mutate(
      { body: audienceBody(form), picture: null },
      {
        onSuccess: () => {
          toast(t("list.saved", { name: form.name }), "success");
          onClose();
        },
      },
    );
  });

  return (
    <FormSheet
      title={audience ? t("audiences.edit") : t("audiences.add")}
      onSubmit={(event) => void submit(event)}
      onClose={onClose}
      saving={save.isPending}
      problem={errorText(save.error)}
    >
      <Input label={t("audiences.name")} hint={t("audiences.nameHint")} data-testid="field-name" {...field("name")} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Input label={t("audiences.ageMin")} inputMode="numeric" {...field("age_min")} />
        <Input label={t("audiences.ageMax")} inputMode="numeric" {...field("age_max")} />
      </div>
      <Select label={t("audiences.gender")} {...field("gender_focus")}>
        {GENDERS.map((one) => (
          <option key={one} value={one}>
            {t(`audiences.gender.${one}`)}
          </option>
        ))}
      </Select>
      <Select label={t("audiences.place")} {...field("location_type")}>
        <option value="">{t("audiences.anyPlace")}</option>
        {PLACES.map((one) => (
          <option key={one} value={one}>
            {t(`audiences.place.${one}`)}
          </option>
        ))}
      </Select>
      <Select label={t("audiences.language")} {...field("language")}>
        {Object.entries(LANGUAGES).map(([code, name]) => (
          <option key={code} value={code}>
            {name}
          </option>
        ))}
      </Select>
      <Select label={t("audiences.reading")} {...field("reading_level")}>
        {READING_LEVELS.map((one) => (
          <option key={one} value={one}>
            {t(`audiences.reading.${one}`)}
          </option>
        ))}
      </Select>
      <Select label={t("audiences.spending")} {...field("spending")}>
        <option value="">{t("audiences.anySpending")}</option>
        {SPENDING.map((one) => (
          <option key={one} value={one}>
            {t(`audiences.spending.${one}`)}
          </option>
        ))}
      </Select>
      <Textarea label={t("audiences.interests")} hint={t("audiences.interestsHint")} {...field("interests")} />
    </FormSheet>
  );
}
