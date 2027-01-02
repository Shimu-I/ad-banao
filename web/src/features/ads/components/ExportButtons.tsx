import { BadgeCheck, Download, Share2 } from "lucide-react";
import { type RefObject, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { pictureName, saveFile } from "@/shared/lib/saveFile";
import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, useToast } from "@/shared/ui";

import { type Ad, fetchApproved, useApprove, type useCheck, useIsFixing } from "../api";
import { levelOf } from "../levels";
import { saveAndCopy, share, type ShareOutcome } from "../share";

/** Props of {@link ExportButtons}. */
export interface ExportButtonsProps {
  ad: Ad;
  check: ReturnType<typeof useCheck>;
  /** The words to share with the picture; null while they are not known yet. */
  text: string | null;
  /** Takes the focus after approving, because the button that had it cannot be pressed any more. */
  heading: RefObject<HTMLElement | null>;
}

/** What the sentence under the buttons says. The server enforces the same rules; this only explains them. */
function hintOf({ approved }: Ad, { isFetching, data: found }: ReturnType<typeof useCheck>): string {
  if (isFetching) return "ads.checking";
  if (approved) return "ads.hint.approved";
  if (!found?.current) return "ads.hint.unchecked";
  if (found.result === "verified")
    return found.checks.some((one) => levelOf(one) === "advice") ? "ads.hint.advice" : "ads.hint.verified";
  return found.result === "issue_found" ? "ads.hint.issue_found" : "ads.hint.cannot_verify";
}

const SAID: Record<Exclude<ShareOutcome, "dismissed">, string> = {
  shared: "ads.shared",
  blocked: "ads.shareAgain",
  copied: "ads.savedAndCopied",
  saved: "ads.savedOnly",
};

/** Approve, Download and Share. An ad can leave the app only while the version it shows is approved. */
export function ExportButtons({ ad, check, text, heading }: ExportButtonsProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const approve = useApprove(ad.id);
  const [busy, setBusy] = useState<"download" | "share" | null>(null);
  /** A picture the browser would not share without another click, and the version it belongs to. */
  const waiting = useRef<{ version: string; picture: File } | null>(null);

  const fixing = useIsFixing(ad.id);
  const hint = fixing ? "ads.fixing" : hintOf(ad, check);
  const ready = ad.approved && !check.isFetching && !fixing;

  const onApprove = () => {
    approve.mutate(undefined, {
      onSuccess: () => {
        heading.current?.focus({ preventScroll: true });
        toast(t("ads.approvedNow"), "success");
      },
      onError: (error) => {
        toast(errorText(error), "error");
      },
    });
  };

  const load = async () =>
    new File([await fetchApproved(ad.id)], pictureName(ad.product_name, ad.size), { type: "image/png" });

  const run = async (what: "download" | "share", work: () => Promise<void>) => {
    setBusy(what);
    try {
      await work();
    } catch (error) {
      toast(errorText(error), "error");
    } finally {
      setBusy(null);
    }
  };

  const onDownload = () =>
    run("download", async () => {
      const picture = await load();
      saveFile(picture, picture.name);
      toast(t("ads.downloaded"), "success");
    });

  const onShare = () =>
    run("share", async () => {
      const words = text ?? "";
      const kept = waiting.current?.version === ad.updated_at ? waiting.current.picture : null;
      waiting.current = null;
      const picture = kept ?? (await load());
      let outcome = await share(picture, words);
      if (outcome === "blocked") {
        // The click was too long ago, because the picture had to come first. A second refusal has another reason.
        if (kept) outcome = await saveAndCopy(picture, words);
        else waiting.current = { version: ad.updated_at, picture };
      }
      if (outcome !== "dismissed") toast(t(SAID[outcome]), outcome === "blocked" ? "info" : "success");
    });

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <Button
          variant={ready ? "secondary" : "primary"}
          disabled={hint !== "ads.hint.verified" && hint !== "ads.hint.advice"}
          loading={approve.isPending}
          onClick={onApprove}
          aria-describedby="export-hint"
          data-testid="approve"
        >
          {approve.isPending ? null : <BadgeCheck aria-hidden="true" className="size-5" />}
          {t(ad.approved ? "ads.approved" : "ads.approve")}
        </Button>
        <Button
          variant={ready ? "primary" : "secondary"}
          disabled={!ready}
          loading={busy === "download"}
          onClick={() => void onDownload()}
          aria-describedby="export-hint"
          data-testid="download"
        >
          {busy === "download" ? null : <Download aria-hidden="true" className="size-5" />}
          {t("ads.download")}
        </Button>
        <Button
          variant="secondary"
          disabled={!ready || text === null}
          loading={busy === "share"}
          onClick={() => void onShare()}
          aria-describedby="export-hint"
          data-testid="share"
        >
          {busy === "share" ? null : <Share2 aria-hidden="true" className="size-5" />}
          {t("ads.share")}
        </Button>
      </div>
      <p id="export-hint" role="status" className="text-fg-soft" data-testid="approval-hint">
        {t(hint)}
      </p>
    </div>
  );
}
