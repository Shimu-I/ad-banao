import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Notice } from "@/shared/ui";

import { useAskOpinion } from "../api";

/** Offers to have an AI look at the finished picture. A copy of it leaves the site, so it runs only when asked. */
export function AskOpinion({ adId, disabled }: { adId: number; disabled: boolean }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const { mutate, isPending, error } = useAskOpinion(adId);
  return (
    <div className="flex flex-col items-start gap-2">
      <Button
        variant="ghost"
        loading={isPending}
        disabled={disabled}
        onClick={() => {
          mutate();
        }}
        aria-describedby="ask-opinion-hint"
        data-testid="ask-opinion"
      >
        {t("ads.opinion.button")}
      </Button>
      <p id="ask-opinion-hint" className="text-caption text-fg-soft">
        {t("ads.opinion.hint")}
      </p>
      <Notice tone="info">{isPending ? t("ads.opinion.looking") : ""}</Notice>
      <Notice tone="error">{errorText(error)}</Notice>
    </div>
  );
}
