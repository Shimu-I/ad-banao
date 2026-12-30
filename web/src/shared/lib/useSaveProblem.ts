import { useTranslation } from "react-i18next";

import { PictureError } from "@/shared/api/collection";

import { useErrorText } from "./useErrorText";

/**
 * Words for a form that could not be saved, and for one whose details were saved without its picture.
 *
 * @param nameTaken - The locale key for a name that is in use (409).
 */
export function useSaveProblem(nameTaken: string): (error: unknown) => string {
  const { t } = useTranslation();
  const formText = useErrorText({ 409: nameTaken });
  const pictureText = useErrorText();
  return (error) =>
    error instanceof PictureError ? `${t("list.pictureRefused")} ${pictureText(error.cause)}` : formText(error);
}
