import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";
import { errorSentence } from "@/shared/api/errorSentence";

/**
 * Words for a failed call, in the page's language where it knows the reason.
 *
 * @param byStatus - Locale keys for the statuses this form has its own words for.
 * @returns A function from what was thrown to a sentence; empty when nothing was.
 */
export function useErrorText(byStatus: Partial<Record<number, string>> = {}): (error: unknown) => string {
  const { t } = useTranslation();
  return (error) => {
    if (!error) return "";
    const key = error instanceof ApiError ? byStatus[error.status] : undefined;
    return key ? t(key) : errorSentence(error, t("auth.enet"), t("auth.failed"));
  };
}
