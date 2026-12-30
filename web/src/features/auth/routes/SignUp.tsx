import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useToast } from "@/shared/ui";

import { type PendingSignup, useConfirmSignUp, useResendSignUpCode } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { CodeForm } from "../components/CodeForm";
import { SignUpForm } from "../components/SignUpForm";
import { linkStyles } from "../components/TextLink";
import { useAuthSearch } from "../useAuthSearch";

/** Create an account: the form, then the code from the email. No account exists until the right code is typed. */
export function SignUp() {
  const { goOn, linkTo } = useAuthSearch();
  const [pending, setPending] = useState<PendingSignup | null>(null);
  const [problem, setProblem] = useState("");
  const back = (sentence = "") => {
    setProblem(sentence);
    setPending(null);
  };
  return pending ? (
    <CodeStep pending={pending} onBack={back} onDone={goOn} />
  ) : (
    <SignUpForm problem={problem} signInHref={linkTo("/signin")} onPending={setPending} onDone={goOn} />
  );
}

function CodeStep({
  pending,
  onBack,
  onDone,
}: {
  pending: PendingSignup;
  onBack: (sentence?: string) => void;
  onDone: () => void;
}) {
  const { t } = useTranslation();
  const toast = useToast();
  const confirm = useConfirmSignUp(pending.signup_token);
  const resend = useResendSignUpCode(pending.signup_token);
  return (
    <AuthLayout
      title={t("auth.cdt")}
      tabTitle={t("auth.cdt")}
      lede={<span data-testid="signup-code-intro">{t("auth.cds", { e: pending.email, m: pending.code_minutes })}</span>}
    >
      <CodeForm
        confirm={confirm}
        resend={resend}
        submitLabel={t("auth.cdb")}
        wait={{ first: pending.resend_after, again: pending.resend_after }}
        testId="signup-code"
        onGone={onBack}
        onConfirmed={() => {
          toast(t("auth.verify.done"), "success");
          onDone();
        }}
      />
      <button
        type="button"
        className={`${linkStyles} min-h-touch self-center`}
        data-testid="signup-code-back"
        onClick={() => {
          onBack();
        }}
      >
        {t("auth.cdback")}
      </button>
    </AuthLayout>
  );
}
