import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";

import { linkStyles } from "./TextLink";

const REFUSALS = ["disposable_email", "undeliverable_domain", "special_use_domain", "email_typo"];

/** Whether a refused sign-up is about the address itself, so the words belong under its box. */
export const isEmailProblem = (error: unknown): boolean => error instanceof ApiError && REFUSALS.includes(error.code);

/** Props of {@link EmailProblem}. */
export interface EmailProblemProps {
  error: ApiError;
  /** Take the domain the server suggests. */
  onUse: (domain: string) => void;
  /** Send the address as it was typed. */
  onKeep: () => void;
}

/** Why an address was refused; for a likely typing mistake, two buttons that settle it. */
export function EmailProblem({ error, onUse, onKeep }: EmailProblemProps) {
  const { t } = useTranslation();
  const suggestion = (error.details as { suggestion?: unknown } | null)?.suggestion;
  if (error.code !== "email_typo" || typeof suggestion !== "string") return t(`auth.${error.code}`);
  return (
    <>
      {t("auth.etypo", { d: suggestion })}{" "}
      <button
        type="button"
        className={linkStyles}
        data-testid="signup-use-suggestion"
        onClick={() => {
          onUse(suggestion);
        }}
      >
        {t("auth.euse", { d: suggestion })}
      </button>
      {" · "}
      <button type="button" className={linkStyles} data-testid="signup-keep-domain" onClick={onKeep}>
        {t("auth.ekeep")}
      </button>
    </>
  );
}
