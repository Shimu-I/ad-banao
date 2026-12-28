import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { UserRound } from "lucide-react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import type { User } from "@/features/auth";
import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Input, Notice, Select, useToast } from "@/shared/ui";

import { updateProfile } from "../api";
import { LONGEST, type ProfileForm, profileForm, profileSchema } from "../schemas";
import { ProfileCard } from "./ProfileCard";

/** The name, business, phone and language of the person; the email address cannot be changed. */
export function DetailsForm({ user }: { user: User }) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const save = useMutation({
    // An empty box clears the old value.
    mutationFn: (form: ProfileForm) =>
      updateProfile({ ...form, business_name: form.business_name || null, phone: form.phone || null }),
    onSuccess: () => {
      toast(t("profile.saved"), "success");
    },
  });
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(profileSchema),
    defaultValues: profileForm(user),
  });
  const problem = formState.errors.display_name?.message;
  const submit = handleSubmit((form) => {
    save.mutate(form);
  });
  const optional = (label: string) => (
    <>
      {label} <small className="font-normal text-fg-soft">{t("editor.optional")}</small>
    </>
  );

  return (
    <ProfileCard icon={UserRound} title={t("profile.details")} lede={t("profile.details.lede")}>
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <Input label={t("auth.em")} type="email" value={user.email} disabled />
        <div className="grid items-start gap-4 sm:grid-cols-2">
          <Input
            label={t("admin.name")}
            autoComplete="name"
            maxLength={LONGEST.display_name}
            error={problem && t(problem)}
            data-testid="profile-name"
            {...register("display_name")}
          />
          <Input
            label={optional(t("profile.business"))}
            autoComplete="organization"
            maxLength={LONGEST.business_name}
            data-testid="profile-business"
            {...register("business_name")}
          />
          <Input
            label={optional(t("admin.user.phone"))}
            type="tel"
            autoComplete="tel"
            maxLength={LONGEST.phone}
            data-testid="profile-phone"
            {...register("phone")}
          />
          <Select label={t("admin.language")} data-testid="profile-language" {...register("language")}>
            <option value="en">English</option>
            <option value="bn">বাংলা</option>
          </Select>
        </div>
        <Notice tone="error" data-testid="profile-error">
          {errorText(save.error)}
        </Notice>
        <Button type="submit" className="self-start" loading={save.isPending} data-testid="profile-save">
          {t("profile.save")}
        </Button>
      </form>
    </ProfileCard>
  );
}
