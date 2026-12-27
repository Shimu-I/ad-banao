import { useQuery } from "@tanstack/react-query";
import { useSearch } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";

import { go } from "@/shared/lib/nav";
import { useToast } from "@/shared/ui";

import { useConfirmEmail, useResendEmailCode } from "../api";
import { AuthLayout } from "../components/AuthLayout";
import { CodeForm } from "../components/CodeForm";
import { Notice } from "../components/Notice";
import { linkStyles } from "../components/TextLink";
import { logout, meQuery } from "../session";
import { useAuthSearch } from "../useAuthSearch";

/** Confirm the address of an account that has not done so yet. The router opens it in place of the page wanted. */
export function VerifyEmail() {
  const { t } = useTranslation();
  const toast = useToast();
  const { goOn } = useAuthSearch();
  const search: Record<string, unknown> = useSearch({ strict: false });
  const brokenLink = search.email_link === "invalid";
  const { data: user } = useQuery(meQuery);
  const signOut = () => {
    void logout()
      .catch(() => undefined) // offline: signed out on this device all the same
      .finally(() => {
        go("/next/");
      });
  };
  return (
    <AuthLayout
      title={t("auth.verify.title")}
      tabTitle={t("auth.verify.title")}
      lede={<span data-testid="email-gate">{t("auth.verify.body", { email: user?.email ?? "" })}</span>}
    >
      {brokenLink ? <Notice tone="error">{t("auth.verify.link")}</Notice> : null}
      <CodeForm
        confirm={useConfirmEmail()}
        resend={useResendEmailCode()}
        submitLabel={t("auth.verify.submit")}
        testId="email-code"
        onConfirmed={() => {
          toast(t("auth.verify.done"), "success");
          goOn();
        }}
      />
      <button type="button" className={`${linkStyles} min-h-touch self-center`} onClick={signOut}>
        {t("auth.verify.signOut")}
      </button>
    </AuthLayout>
  );
}
