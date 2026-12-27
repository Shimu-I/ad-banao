import { zodResolver } from "@hookform/resolvers/zod";
import type { UseMutationResult } from "@tanstack/react-query";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";
import { Button, Input } from "@/shared/ui";

import { codeSchema } from "../schemas";
import { useErrorText } from "../useErrorText";
import { Notice } from "./Notice";
import { linkStyles } from "./TextLink";
import { useCountdown } from "./useCountdown";

/** Props of {@link CodeForm}. */
export interface CodeFormProps {
  /** Checks the code. */
  confirm: Pick<UseMutationResult<unknown, Error, string>, "mutate" | "error" | "isPending" | "reset">;
  /** Emails a new code. */
  resend: Pick<UseMutationResult<unknown, Error, void>, "mutate" | "error" | "isPending" | "isSuccess" | "reset">;
  onConfirmed: () => void;
  /** Called when the server no longer knows this sign-up, so no code can be right. */
  onGone?: (sentence: string) => void;
  submitLabel: string;
  /** Seconds before the first new code may be asked for, and between two. */
  wait?: { first: number; again: number };
  /** The start of the data-testid of each part. */
  testId: string;
}

const SERVER_WAIT = /\b(\d{1,4}) seconds/;

/** The box for the six digits from an email, with a button for a new code. */
export function CodeForm({ confirm, resend, onConfirmed, onGone, submitLabel, wait, testId }: CodeFormProps) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [left, startWait] = useCountdown(wait?.first ?? 0);
  const { register, handleSubmit, setValue, setFocus, formState } = useForm({
    resolver: zodResolver(codeSchema),
    defaultValues: { code: "" },
  });
  useEffect(() => {
    setFocus("code");
  }, [setFocus]);

  const failed = (error: Error) => {
    if (error instanceof ApiError && error.status === 404) onGone?.(error.message);
    const seconds = error instanceof ApiError && error.status === 429 ? SERVER_WAIT.exec(error.message)?.[1] : null;
    if (seconds) startWait(Number(seconds));
  };
  const submit = handleSubmit(({ code }) => {
    resend.reset();
    confirm.mutate(code, { onSuccess: onConfirmed, onError: failed });
  });
  const askAgain = () => {
    confirm.reset();
    resend.mutate(undefined, {
      onSuccess: () => {
        startWait(wait?.again ?? 60);
      },
      onError: failed,
    });
  };
  const problem = formState.errors.code?.message;

  return (
    <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
      <Input
        label={t("auth.cdl")}
        error={problem ? <span data-testid={`${testId}-invalid`}>{t(problem)}</span> : undefined}
        inputMode="numeric"
        autoComplete="one-time-code"
        placeholder="000000"
        className="text-center text-heading tracking-[0.35em]"
        data-testid={testId}
        {...register("code", {
          onChange: (event: { target: { value: string } }) => {
            setValue("code", event.target.value.replace(/\D/g, "").slice(0, 6));
          },
        })}
      />
      <Notice tone="error" data-testid={`${testId}-error`}>
        {errorText(confirm.error ?? resend.error)}
      </Notice>
      <Notice tone="info" data-testid={`${testId}-sent`}>
        {resend.isSuccess ? t("auth.cdn") : null}
      </Notice>
      <Button type="submit" size="lg" loading={confirm.isPending} data-testid={`${testId}-submit`}>
        {submitLabel}
      </Button>
      <button
        type="button"
        className={`${linkStyles} min-h-touch self-center`}
        disabled={left > 0 || resend.isPending}
        onClick={askAgain}
        data-testid={`${testId}-resend`}
      >
        {left > 0 ? t("auth.cdw", { s: left }) : t("auth.cdr")}
      </button>
    </form>
  );
}
