import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { Button, Input, PasswordInput } from "@/shared/ui";

import { useSignIn } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { Notice } from "../components/Notice";
import { TextLink } from "../components/TextLink";
import type { SignInReason } from "../returnPath";
import { signInSchema } from "../schemas";
import { useAuthSearch } from "../useAuthSearch";
import { useErrorText } from "../useErrorText";

const REASONS: Record<SignInReason, string> = {
  expired: "auth.notice.expired",
  suspended: "auth.esusp",
  link: "auth.notice.link",
};

/** Sign in with email and password, then go on to the page the person wanted. */
export function SignIn() {
  const { t } = useTranslation();
  const { reason, goOn, linkTo } = useAuthSearch();
  const signIn = useSignIn();
  // One sentence for a wrong password and for an unknown address, and no field is marked: neither is given away.
  const errorText = useErrorText({ 401: "auth.ecred", 403: "auth.esusp" });
  const { register, handleSubmit, setFocus, formState } = useForm({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: "", password: "" },
  });
  useEffect(() => {
    setFocus("email");
  }, [setFocus]);
  const { email, password } = formState.errors;
  const submit = handleSubmit((values) => {
    signIn.mutate(values, { onSuccess: goOn });
  });

  return (
    <AuthLayout title={t("auth.wb")} tabTitle={t("auth.si")} lede={t("auth.wbs")}>
      {reason && !signIn.error ? (
        <Notice tone={reason === "suspended" ? "error" : "info"} data-testid="signin-reason">
          {t(REASONS[reason])}
        </Notice>
      ) : null}
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <Input
          label={t("auth.em")}
          type="email"
          autoComplete="email"
          placeholder={t("auth.emp")}
          error={email?.message && t(email.message)}
          data-testid="signin-email"
          {...register("email")}
        />
        <PasswordInput
          label={t("auth.pw")}
          autoComplete="current-password"
          placeholder={t("auth.pwp")}
          error={password?.message && t(password.message)}
          data-testid="signin-password"
          {...register("password")}
        />
        <TextLink href="/next/forgot" className="self-end" data-testid="signin-forgot">
          {t("auth.fg")}
        </TextLink>
        <Notice tone="error" data-testid="signin-error">
          {errorText(signIn.error)}
        </Notice>
        <Button type="submit" size="lg" loading={signIn.isPending} data-testid="signin-submit">
          {t("auth.si")}
        </Button>
      </form>
      <p className="text-center">
        {t("auth.nw")}{" "}
        <TextLink href={linkTo("/signup")} data-testid="signin-to-signup">
          {t("auth.ca")}
        </TextLink>
      </p>
      <p className="text-center text-caption">
        <TextLink href="/next/">{t("auth.skip")}</TextLink>
      </p>
    </AuthLayout>
  );
}
