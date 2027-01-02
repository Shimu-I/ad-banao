import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";
import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Notice } from "@/shared/ui";

import { useReadBack } from "../api";

/** Offers to read the words back out of the finished picture. It loads a few MB, so it runs only when asked. */
export function ReadBack({ adId, disabled }: { adId: number; disabled: boolean }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [step, setStep] = useState("");
  const { mutate, isPending, error } = useReadBack(adId, setStep);
  return (
    <div className="flex flex-col items-start gap-2">
      <Button
        variant="ghost"
        loading={isPending}
        disabled={disabled}
        onClick={() => {
          mutate();
        }}
        aria-describedby="read-back-hint"
        data-testid="read-back"
      >
        {t("ads.read.button")}
      </Button>
      <p id="read-back-hint" className="text-caption text-fg-soft">
        {t("ads.read.hint")}
      </p>
      <Notice tone="info">{isPending ? step : ""}</Notice>
      <Notice tone="error">{error instanceof ApiError ? errorText(error) : error ? t("ads.read.failed") : ""}</Notice>
    </div>
  );
}
