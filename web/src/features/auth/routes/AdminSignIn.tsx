import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { Button, Input, PasswordInput } from "@/shared/ui";

import { useAdminSignIn } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { Notice } from "../components/Notice";
import { TextLink } from "../components/TextLink";
import { adminSignInSchema } from "../schemas";
import { useAuthSearch } from "../useAuthSearch";
import { useErrorText } from "../useErrorText";

/** The admins' own sign-in, with the secret word. The admin pages open only after it. */
export function AdminSignIn() {
  const { t } = useTranslation();
  const { goOn, reason } = useAuthSearch("/admin");
  const signIn = useAdminSignIn();
  // One sentence whichever of the three was wrong, so nothing tells an address of an admin from another.
  const errorText = useErrorText({ 401: "auth.admin.refused", 403: "auth.esusp" });
  const { register, handleSubmit, resetField, formState } = useForm({
    resolver: zodResolver(adminSignInSchema),
    defaultValues: { email: "", password: "", secretWord: "" },
  });
  const { email, password, secretWord } = formState.errors;
  const submit = handleSubmit((values) => {
    signIn.mutate(
      { email: values.email, password: values.password, secret_word: values.secretWord },
      {
        onSuccess: goOn,
        onError: () => {
          resetField("secretWord");
        },
      },
    );
  });

  return (
    <AuthLayout
      badge={t("auth.admin.badge")}
      title={t("auth.admin.title")}
      tabTitle={t("auth.admin.title")}
      lede={t("auth.admin.sub")}
    >
      {reason === "expired" && !signIn.error ? <Notice tone="info">{t("auth.notice.expired")}</Notice> : null}
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-3">
        <Input
          label={t("auth.admin.email")}
          type="email"
          autoComplete="username"
          error={email?.message && t(email.message)}
          data-testid="admin-email"
          {...register("email")}
        />
        <PasswordInput
          label={t("auth.pw")}
          autoComplete="current-password"
          error={password?.message && t(password.message)}
          data-testid="admin-password"
          {...register("password")}
        />
        <PasswordInput
          label={t("auth.admin.secret")}
          autoComplete="off"
          hint={t("auth.admin.hint")}
          error={secretWord?.message && t(secretWord.message)}
          data-testid="admin-secret"
          {...register("secretWord")}
        />
        <Notice tone="error" data-testid="admin-error">
          {errorText(signIn.error)}
        </Notice>
        <Button type="submit" size="lg" loading={signIn.isPending} data-testid="admin-signin">
          {t("auth.admin.submit")}
        </Button>
      </form>
      <p className="text-center">
        <TextLink href="/next/signin">{t("auth.admin.normal")}</TextLink>
      </p>
      <p className="text-center text-caption text-fg-soft">{t("auth.admin.note")}</p>
    </AuthLayout>
  );
}
