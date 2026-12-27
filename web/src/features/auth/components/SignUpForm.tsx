import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { Trans, useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";
import { Button, Checkbox, Input, PasswordInput } from "@/shared/ui";

import { type PendingSignup, useSignUp } from "../api";
import { signUpSchema } from "../schemas";
import { useErrorText } from "../useErrorText";
import { AuthLayout } from "./AuthLayout";
import { EmailProblem, isEmailProblem } from "./EmailProblem";
import { Notice } from "./Notice";
import { TextLink } from "./TextLink";

/** Props of {@link SignUpForm}. */
export interface SignUpFormProps {
  /** Why the person is back at the form, when a code step failed. */
  problem: string;
  signInHref: string;
  /** A code was emailed. */
  onPending: (pending: PendingSignup) => void;
  /** The account exists already, because the server has no email set up. */
  onDone: () => void;
}

/** The first step of signing up: address, password and the terms. */
export function SignUpForm({ problem, signInHref, onPending, onDone }: SignUpFormProps) {
  const { t } = useTranslation();
  const signUp = useSignUp();
  const errorText = useErrorText({ 409: "auth.edup" });
  const { register, handleSubmit, setFocus, setValue, getValues, formState } = useForm({
    resolver: zodResolver(signUpSchema),
    defaultValues: { email: "", password: "", terms: false, keepDomain: false },
  });
  useEffect(() => {
    setFocus("email");
  }, [setFocus]);

  const submit = handleSubmit(({ email, password, keepDomain }) => {
    signUp.mutate(
      {
        email,
        password,
        display_name: email.split("@")[0],
        business_name: null,
        confirm_email_domain: keepDomain,
      },
      {
        onSuccess: (answer) => {
          if ("signup_token" in answer) onPending(answer);
          else onDone();
        },
        onError: (error) => {
          if (isEmailProblem(error)) setFocus("email");
        },
      },
    );
  });

  const { errors } = formState;
  const refused = signUp.error instanceof ApiError && isEmailProblem(signUp.error) ? signUp.error : null;
  const emailError = errors.email?.message ? (
    t(errors.email.message)
  ) : refused ? (
    <EmailProblem
      error={refused}
      onUse={(domain) => {
        setValue("email", getValues("email").trim().replace(/@.*$/, `@${domain}`));
        signUp.reset();
        setFocus("email");
      }}
      onKeep={() => {
        setValue("keepDomain", true);
        void submit();
      }}
    />
  ) : null;

  return (
    <AuthLayout title={t("auth.cy")} tabTitle={t("auth.cacc")} lede={t("auth.cys")}>
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <Input
          label={t("auth.em")}
          type="email"
          autoComplete="email"
          placeholder={t("auth.emp")}
          error={emailError && <span data-testid="signup-email-error">{emailError}</span>}
          data-testid="signup-email"
          {...register("email", {
            onChange: () => {
              setValue("keepDomain", false);
              if (refused) signUp.reset();
            },
          })}
        />
        <PasswordInput
          label={t("auth.pw")}
          autoComplete="new-password"
          placeholder={t("auth.cpp")}
          hint={errors.password ? undefined : t("auth.eps")}
          error={errors.password?.message && t(errors.password.message)}
          data-testid="signup-password"
          {...register("password")}
        />
        <Checkbox
          label={
            <Trans
              i18nKey="auth.agree"
              components={{
                terms: <TextLink href="/next/terms" target="_blank" rel="noopener" />,
                privacy: <TextLink href="/next/privacy" target="_blank" rel="noopener" />,
              }}
            />
          }
          error={errors.terms?.message && t(errors.terms.message)}
          data-testid="signup-terms"
          {...register("terms")}
        />
        <Notice tone="error" data-testid="signup-error">
          {refused ? null : errorText(signUp.error) || problem}
        </Notice>
        <Button type="submit" size="lg" loading={signUp.isPending} data-testid="signup-submit">
          {t("auth.cacc")}
        </Button>
      </form>
      <p className="text-center">
        {t("auth.ah")} <TextLink href={signInHref}>{t("auth.si")}</TextLink>
      </p>
      <p className="text-center text-caption text-fg-soft">{t("auth.note")}</p>
    </AuthLayout>
  );
}
