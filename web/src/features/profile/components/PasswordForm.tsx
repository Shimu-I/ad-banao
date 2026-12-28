import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { LockKeyhole } from "lucide-react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Notice, PasswordInput, useToast } from "@/shared/ui";

import { changePassword } from "../api";
import { passwordSchema } from "../schemas";
import { ProfileCard } from "./ProfileCard";

/** Changes the password; the person must know the old one. */
export function PasswordForm() {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const { register, handleSubmit, formState, reset } = useForm({
    resolver: zodResolver(passwordSchema),
    defaultValues: { current: "", next: "" },
  });
  const save = useMutation({
    mutationFn: ({ current, next }: { current: string; next: string }) => changePassword(current, next),
    onSuccess: () => {
      reset();
      toast(t("profile.password.saved"), "success");
    },
  });
  const { current, next } = formState.errors;
  const submit = handleSubmit((form) => {
    save.mutate(form);
  });

  return (
    <ProfileCard icon={LockKeyhole} title={t("profile.password")} lede={t("profile.password.lede")}>
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <PasswordInput
          label={t("profile.password.current")}
          autoComplete="current-password"
          error={current?.message && t(current.message)}
          data-testid="password-current"
          {...register("current")}
        />
        <PasswordInput
          label={
            <>
              {t("pw.new")} <small className="font-normal text-fg-soft">{t("profile.password.rule")}</small>
            </>
          }
          autoComplete="new-password"
          error={next?.message && t(next.message)}
          data-testid="password-new"
          {...register("next")}
        />
        <Notice tone="error" data-testid="password-error">
          {errorText(save.error)}
        </Notice>
        <Button
          type="submit"
          variant="secondary"
          className="self-start"
          loading={save.isPending}
          data-testid="password-save"
        >
          {t("profile.password.save")}
        </Button>
      </form>
      <div className="rounded-control bg-sunken p-4 text-caption">
        <b>{t("profile.safe")}</b>
        <ul className="list-disc pl-5 text-fg-soft">
          <li>{t("profile.safe.1")}</li>
          <li>{t("profile.safe.2")}</li>
        </ul>
      </div>
    </ProfileCard>
  );
}
