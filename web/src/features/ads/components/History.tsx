import { useTranslation } from "react-i18next";

import { formatDate } from "@/shared/lib/dates";
import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, ErrorState, Skeleton, SkeletonGroup, useToast } from "@/shared/ui";

import { useHistory, useRevert, versionUrl } from "../api";
import { StatusChip } from "./StatusChip";

/** Every version of an ad with its picture, newest first, and the way back to an earlier one. */
export function History({ adId }: { adId: number }) {
  const { t, i18n } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const history = useHistory(adId);
  const revert = useRevert(adId);
  const versions = history.data?.pages.flatMap(({ items }) => items);

  const numeral = (version: number) => version.toLocaleString(i18n.language === "bn" ? "bn-BD" : "en-US");

  const goBack = (version: number) => {
    revert.mutate(version, {
      onSuccess: () => {
        toast(t("ads.reverted", { version: numeral(version) }), "success");
      },
      onError: (error) => {
        toast(errorText(error), "error");
      },
    });
  };

  return (
    <section aria-labelledby="history" className="flex flex-col gap-3">
      <h2 id="history" className="text-heading font-semibold">
        {t("ads.history")}
      </h2>
      <p className="text-fg-soft">{t("ads.historyText")}</p>
      {versions ? (
        <ul data-testid="versions" className="flex flex-col gap-3">
          {versions.map(({ version_no: version, headline, current, approved, created_at }) => (
            <li
              key={version}
              data-testid="version"
              data-version={version}
              className="flex flex-wrap items-center gap-4 rounded-card border border-line bg-surface p-3"
            >
              <img
                src={versionUrl(adId, version)}
                alt=""
                loading="lazy"
                className="size-20 shrink-0 rounded-control bg-sunken object-contain"
              />
              <div className="flex min-w-40 flex-1 flex-col gap-1">
                <h3 className="font-semibold">{t("ads.version", { version: numeral(version) })}</h3>
                <p className="wrap-anywhere">{headline}</p>
                <p className="text-caption text-fg-soft">{formatDate(created_at, i18n.language, true)}</p>
                {approved ? <StatusChip status="approved" /> : null}
              </div>
              {current ? (
                <p className="font-medium text-fg-soft">{t("ads.current")}</p>
              ) : (
                <Button
                  variant="secondary"
                  loading={revert.isPending && revert.variables === version}
                  disabled={revert.isPending && revert.variables !== version}
                  onClick={() => {
                    goBack(version);
                  }}
                  aria-label={t("ads.useOne", { version: numeral(version) })}
                  data-testid="version-use"
                >
                  {t("ads.use")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      ) : history.error ? (
        <ErrorState error={history.error} onRetry={() => void history.refetch()} retrying={history.isFetching} />
      ) : (
        <SkeletonGroup>
          <Skeleton className="h-26 rounded-card" />
        </SkeletonGroup>
      )}
      {history.hasNextPage ? (
        <Button
          variant="secondary"
          className="self-start"
          loading={history.isFetchingNextPage}
          onClick={() => void history.fetchNextPage()}
          data-testid="more-versions"
        >
          {t("ads.olderVersions")}
        </Button>
      ) : null}
    </section>
  );
}
