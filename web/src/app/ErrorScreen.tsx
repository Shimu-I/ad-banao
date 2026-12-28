import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";

/** Props of {@link ErrorScreen}. */
export interface ErrorScreenProps {
  /** What was thrown. Only the request id of an API error is shown; its text is not meant for the person. */
  error: unknown;
}

/** Shown instead of a page that failed: says so in plain words and offers a reload and the way home. */
export function ErrorScreen({ error }: ErrorScreenProps) {
  const { t } = useTranslation();
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <main className="mx-auto max-w-2xl px-4 py-24 text-center">
      <div role="alert">
        <h1 className="text-4xl font-semibold">{t("error.title")}</h1>
        <p className="mt-3 text-fg-soft">{t("error.body")}</p>
        {requestId ? <p className="mt-3 text-fg-soft">{t("error.reference", { id: requestId })}</p> : null}
        <p className="mt-6 flex justify-center gap-6 font-sans font-semibold text-outline">
          <button
            type="button"
            className="cursor-pointer underline"
            onClick={() => {
              window.location.reload();
            }}
          >
            {t("error.reload")}
          </button>
          <a href="/next/" className="underline">
            AdBanao
          </a>
        </p>
      </div>
    </main>
  );
}
