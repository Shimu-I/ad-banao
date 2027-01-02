import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Input, Notice } from "@/shared/ui";
import { serverText } from "@/shared/i18n/serverWords";

import { useForgotPassword } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { TextLink } from "../components/TextLink";
import { forgotSchema } from "../schemas";

/** Ask for a link to set a new password. The answer never says whether the address has an account. */
export function ForgotPassword() {
  const { t } = useTranslation();
  const forgot = useForgotPassword();
  const errorText = useErrorText();
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: "" },
  });
  const problem = formState.errors.email?.message;
  const submit = handleSubmit(({ email }) => {
    forgot.mutate(email);
  });
  const back = (
    <p className="text-center">
      <TextLink href="/signin">{t("pw.back")}</TextLink>
    </p>
  );

  if (forgot.data)
    return (
      <AuthLayout title={t("pw.forgot.sentTitle")} tabTitle={t("pw.forgot.sentTitle")}>
        <Notice tone="info" data-testid="forgot-sent">
          {serverText(forgot.data.detail, forgot.data.words)}
        </Notice>
        <p className="text-fg-soft">{t("pw.forgot.tips")}</p>
        <Button variant="secondary" onClick={forgot.reset}>
          {t("pw.forgot.again")}
        </Button>
        {back}
      </AuthLayout>
    );
  return (
    <AuthLayout title={t("pw.forgot.title")} tabTitle={t("pw.forgot.title")} lede={t("pw.forgot.lede")}>
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <Input
          label={t("auth.em")}
          type="email"
          autoComplete="email"
          placeholder={t("auth.emp")}
          error={problem && t(problem)}
          data-testid="forgot-email"
          {...register("email")}
        />
        <Notice tone="error" data-testid="forgot-error">
          {errorText(forgot.error)}
        </Notice>
        <Button type="submit" size="lg" loading={forgot.isPending} data-testid="forgot-submit">
          {t("pw.forgot.send")}
        </Button>
      </form>
      {back}
    </AuthLayout>
  );
}
