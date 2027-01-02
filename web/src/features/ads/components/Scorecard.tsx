import { useRef } from "react";
import { useTranslation } from "react-i18next";

import { serverText } from "@/shared/i18n/serverWords";
import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Notice, Skeleton, SkeletonGroup, useToast } from "@/shared/ui";

import { type Ad, type useCheck, useFix } from "../api";
import { grouped, known, levelOf } from "../levels";
import { canRead } from "../readPicture";
import { AskOpinion } from "./AskOpinion";
import { CheckRow } from "./CheckRow";
import { ReadBack } from "./ReadBack";

/** What the server's checks found, by category: what stops the ad, what is advice, and a way to repair it. */
export function Scorecard({ ad, check }: { ad: Ad; check: ReturnType<typeof useCheck> }) {
  const { t, i18n } = useTranslation();
  const errorText = useErrorText();
  const toast = useToast();
  const heading = useRef<HTMLHeadingElement>(null);
  const fix = useFix(ad.id);
  const { data: found, error, isFetching } = check;
  const again = () => void check.refetch();
  const nameOf = (module: string) => (i18n.exists(`ads.check.${module}`) ? t(`ads.check.${module}`) : module);

  const fixable = (found?.checks ?? []).filter((one) => one.fixable).map(({ rule }) => rule);
  const repair = (rules: string[]) => {
    fix.mutate(rules, {
      onSuccess: ({ verification, fixed }) => {
        const left = verification.checks.some((one) => rules.includes(one.rule) && levelOf(one) !== "passed");
        if (!fixed.length) toast(t("ads.fix.none"), "info");
        else toast(t(left ? "ads.fix.part" : "ads.fix.done"), left ? "info" : "success");
        if (fixed.length) heading.current?.focus({ preventScroll: true }); // the button that had it is gone
      },
      onError: (reason) => {
        toast(errorText(reason), "error");
      },
    });
  };
  const fixing = fix.isPending ? fix.variables : [];
  const advice = found?.result === "verified" && found.checks.some((one) => levelOf(one) === "advice");

  return (
    <section aria-labelledby="scorecard" className="flex flex-col gap-3 rounded-card border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="scorecard" ref={heading} tabIndex={-1} className="text-heading font-semibold outline-none">
          {t("ads.checks")}
        </h2>
        <Button variant="ghost" loading={isFetching} disabled={fix.isPending} onClick={again} data-testid="check-again">
          {t("ads.checkAgain")}
        </Button>
      </div>
      <Notice tone="error">{isFetching ? "" : errorText(error)}</Notice>
      {found ? (
        <>
          <p role="status" className="font-medium" data-testid="check-result" data-result={known(found.result)}>
            {t(isFetching ? "ads.checking" : advice ? "ads.overall.advice" : `ads.overall.${known(found.result)}`)}
          </p>
          {fixable.length ? (
            <div className="flex flex-wrap items-center gap-3">
              {fixable.length > 1 ? (
                <Button
                  variant="secondary"
                  loading={fixing.length > 1}
                  disabled={isFetching || fixing.length === 1}
                  onClick={() => {
                    repair(fixable);
                  }}
                  data-testid="fix-all"
                >
                  {t("ads.fix.all")}
                </Button>
              ) : null}
              <p className="text-caption text-fg-soft">{t(ad.approved ? "ads.fix.hintApproved" : "ads.fix.hint")}</p>
            </div>
          ) : null}
          <div data-testid="checks" className="flex flex-col divide-y divide-line">
            {grouped(found.checks).map(({ module, checks }) => (
              <section key={module} aria-labelledby={`checks-${module}`} className="py-3">
                <h3 id={`checks-${module}`} className="font-semibold">
                  {nameOf(module)}
                </h3>
                <ul>
                  {checks.map((one, index) => (
                    <CheckRow
                      key={`${one.rule}-${String(index)}`}
                      check={one}
                      name={nameOf(module)}
                      busy={fixing.length === 1 && fixing[0] === one.rule}
                      disabled={isFetching || (fix.isPending && !(fixing.length === 1 && fixing[0] === one.rule))}
                      onFix={() => {
                        repair([one.rule]);
                      }}
                    />
                  ))}
                </ul>
              </section>
            ))}
          </div>
          {found.not_checked.length ? (
            <div className="text-caption text-fg-soft">
              <p className="font-medium">{t("ads.notChecked")}</p>
              {found.not_checked.map((text, index) => (
                <p key={text}>{serverText(text, found.not_checked_words?.[index])}</p>
              ))}
            </div>
          ) : null}
          {canRead() && !found.checks.some(({ module }) => module === "ocr") ? (
            <ReadBack adId={ad.id} disabled={isFetching || fix.isPending} />
          ) : null}
          {found.can_ask_ai ? <AskOpinion adId={ad.id} disabled={isFetching || fix.isPending} /> : null}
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
