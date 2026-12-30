import { CircleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";

import { Button } from "./Button";

/** Props of {@link ErrorState}. */
export interface ErrorStateProps {
  /** What was thrown. Only the request id of an API error is shown; its text is not meant for the person. */
  error?: unknown;
  /** What could not be done; a general sentence when left out. */
  title?: ReactNode;
  /** What to try. */
  description?: ReactNode;
  /** Tries again; without it there is no button. */
  onRetry?: () => void;
  /** The new try is running. */
  retrying?: boolean;
}

/** Shown in place of a part of the page that failed: what happened, what to try, and the number to give when asking. */
export function ErrorState({ error, title, description, onRetry, retrying }: ErrorStateProps) {
  const { t } = useTranslation();
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-2 rounded-card bg-error-bg p-8 text-center font-sans text-error-fg"
    >
      <CircleAlert aria-hidden="true" className="size-10" />
      <h2 className="text-heading font-semibold">{title ?? t("error.title")}</h2>
      <p className="max-w-prose text-body">{description ?? t("ui.error.body")}</p>
      {requestId ? <p className="text-caption break-all">{t("error.reference", { id: requestId })}</p> : null}
      {onRetry ? (
        <Button variant="secondary" className="mt-3" loading={retrying} onClick={onRetry}>
          {t("ui.retry")}
        </Button>
      ) : null}
    </div>
  );
}
