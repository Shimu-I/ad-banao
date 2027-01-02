import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";
import { PictureError } from "@/shared/api/collection";

import { useErrorText } from "./useErrorText";

/**
 * Words for a form that could not be saved, and for one whose details were saved without its picture.
 *
 * @param nameTaken - The locale key for a name that is in use (409).
 * @param pictureWords - Locale keys for the reasons (codes) to refuse a picture that this form has its own words for.
 */
export function useSaveProblem(
  nameTaken: string,
  pictureWords: Partial<Record<string, string>> = {},
): (error: unknown) => string {
  const { t } = useTranslation();
  const formText = useErrorText({ 409: nameTaken });
  const pictureText = useErrorText();
  return (error) => {
    if (!(error instanceof PictureError)) return formText(error);
    const key = error.cause instanceof ApiError ? pictureWords[error.cause.code] : undefined;
    return `${t("list.pictureRefused")} ${key ? t(key) : pictureText(error.cause)}`;
  };
}
