import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { Button, buttonStyles, PasswordInput } from "@/shared/ui";

import { useResetPassword } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { Notice } from "../components/Notice";
import { TextLink } from "../components/TextLink";
import { resetSchema } from "../schemas";
import { useErrorText } from "../useErrorText";

/** Set a new password with the token of the emailed link (/next/reset?token=...). */
export function ResetPassword() {
  const { t } = useTranslation();
  const reset = useResetPassword();
  const errorText = useErrorText();
  // Read from the address itself: the router would turn a token that looks like a number into one.
  const token = new URLSearchParams(window.location.search).get("token") ?? "";
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(resetSchema),
    defaultValues: { password: "" },
  });
  const problem = formState.errors.password?.message;
  const submit = handleSubmit(({ password }) => {
    reset.mutate({ token, new_password: password });
  });

  if (reset.isSuccess)
    return (
      <AuthLayout title={t("pw.reset.done")} tabTitle={t("pw.reset.done")}>
        <Notice tone="info" data-testid="reset-done">
          {t("pw.reset.doneText")}
        </Notice>
        <a href="/next/signin" className={buttonStyles({ size: "lg" })} data-testid="reset-signin">
          {t("pw.reset.signin")}
        </a>
      </AuthLayout>
    );
  if (!token)
    return (
      <AuthLayout title={t("pw.reset.title")} tabTitle={t("pw.reset.title")}>
        <Notice tone="error">{t("pw.reset.noToken")}</Notice>
        <a href="/next/forgot" className={buttonStyles({ size: "lg" })}>
          {t("pw.forgot.title")}
        </a>
      </AuthLayout>
    );
  return (
    <AuthLayout title={t("pw.reset.title")} tabTitle={t("pw.reset.title")} lede={t("pw.reset.lede")}>
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <PasswordInput
          label={t("pw.new")}
          autoComplete="new-password"
          hint={problem ? undefined : t("auth.eps")}
          error={problem && t(problem)}
          data-testid="reset-password"
          {...register("password")}
        />
        <Notice tone="error" data-testid="reset-error">
          {errorText(reset.error)}
        </Notice>
        <Button type="submit" size="lg" loading={reset.isPending} data-testid="reset-submit">
          {t("pw.reset.save")}
        </Button>
      </form>
      <p className="text-center">
        <TextLink href="/next/signin">{t("pw.back")}</TextLink>
      </p>
    </AuthLayout>
  );
}
