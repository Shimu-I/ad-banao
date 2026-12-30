import { CircleCheck, CircleHelp, type LucideIcon, TriangleAlert } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { cn } from "@/shared/lib/utils";
import { Button, Notice, Skeleton, SkeletonGroup } from "@/shared/ui";

import type { useCheck } from "../api";

type Result = "verified" | "issue_found" | "cannot_verify";

const LOOKS: Record<Result, { icon: LucideIcon; className: string }> = {
  verified: { icon: CircleCheck, className: "text-success-fg" },
  issue_found: { icon: TriangleAlert, className: "text-warning-fg" },
  cannot_verify: { icon: CircleHelp, className: "text-fg-soft" },
};
/** A result this page does not know counts as "could not be checked", never as passed. */
const known = (result: string): Result => (Object.hasOwn(LOOKS, result) ? (result as Result) : "cannot_verify");

/** What the server's checks found: each check with its result, what is wrong and what to do about it. */
export function Scorecard({ check }: { check: ReturnType<typeof useCheck> }) {
  const { t, i18n } = useTranslation();
  const errorText = useErrorText();
  const { data: found, error, isFetching } = check;
  const again = () => void check.refetch();

  return (
    <section aria-labelledby="scorecard" className="flex flex-col gap-3 rounded-card border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="scorecard" className="text-heading font-semibold">
          {t("ads.checks")}
        </h2>
        <Button variant="ghost" loading={isFetching} onClick={again} data-testid="check-again">
          {t("ads.checkAgain")}
        </Button>
      </div>
      <Notice tone="error">{isFetching ? "" : errorText(error)}</Notice>
      {found ? (
        <>
          <p role="status" className="font-medium" data-testid="check-result" data-result={known(found.result)}>
            {t(isFetching ? "ads.checking" : `ads.overall.${known(found.result)}`)}
          </p>
          <ul data-testid="checks" className="flex flex-col divide-y divide-line">
            {found.checks.map(({ module, result, message, suggestion }, index) => {
              const { icon: Icon, className } = LOOKS[known(result)];
              const name = `ads.check.${module}`;
              // The server explains in English; a passed check has words of our own in both languages.
              const passed = `ads.passed.${module}`;
              const ours = known(result) === "verified" && i18n.exists(passed);
              return (
                <li key={index} data-check={module} data-result={result} className="flex gap-3 py-3">
                  <Icon aria-hidden="true" className={cn("mt-0.5 size-5 shrink-0", className)} />
                  <div className="flex min-w-0 flex-col gap-1">
                    <p className="font-semibold">
                      {i18n.exists(name) ? t(name) : module}: {t(`ads.result.${known(result)}`)}
                    </p>
                    <p className="text-fg-soft wrap-anywhere" lang={ours ? undefined : "en"}>
                      {ours ? t(passed) : message}
                    </p>
                    {suggestion ? (
                      <p className="wrap-anywhere" lang="en">
                        {suggestion}
                      </p>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
          {found.not_checked.length ? (
            <div className="text-caption text-fg-soft">
              <p className="font-medium">{t("ads.notChecked")}</p>
              {found.not_checked.map((text) => (
                <p key={text} lang="en">
                  {text}
                </p>
              ))}
            </div>
          ) : null}
        </>
      ) : isFetching ? (
        <SkeletonGroup>
          {["price", "claims", "brand", "photo"].map((key) => (
            <Skeleton key={key} className="h-10" />
          ))}
        </SkeletonGroup>
      ) : null}
    </section>
  );
}
