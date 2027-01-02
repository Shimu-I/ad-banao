import { CircleCheck, CircleHelp, CircleX, type LucideIcon, TriangleAlert } from "lucide-react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";
import { Button } from "@/shared/ui";
import { findingText } from "@/shared/i18n/serverWords";

import type { Check } from "../api";
import { known, type Level, levelOf } from "../levels";

const LOOKS: Record<Level, { icon: LucideIcon; className: string }> = {
  stop: { icon: CircleX, className: "text-error-fg" },
  advice: { icon: TriangleAlert, className: "text-warning-fg" },
  passed: { icon: CircleCheck, className: "text-success-fg" },
};

/** Props of {@link CheckRow}. */
export interface CheckRowProps {
  check: Check;
  /** The category in the page's language. */
  name: string;
  busy: boolean;
  disabled: boolean;
  onFix: () => void;
}

/** One result: its colour and word, what was found, what to do about it, and Fix where the server can repair it. */
export function CheckRow({ check, name, busy, disabled, onFix }: CheckRowProps) {
  const { t, i18n } = useTranslation();
  const { module, rule, result, fixable } = check;
  const found = findingText(check);
  const level = levelOf(check);
  const unsure = known(result) === "cannot_verify";
  const { icon: Icon, className } = LOOKS[level];
  // A passed check says what is fine in words of this page; a problem is the server's finding.
  const passed = [`ads.passed.${rule}`, `ads.passed.${module}`].find((key) => i18n.exists(key));
  const ours = level === "passed" ? passed : undefined;
  const word = level === "advice" && !unsure ? "ads.result.advice" : `ads.result.${known(result)}`;
  return (
    <li data-check={module} data-rule={rule} data-result={result} data-level={level} className="flex gap-3 py-2">
      {unsure ? (
        <CircleHelp aria-hidden="true" className={cn("mt-0.5 size-5 shrink-0", className)} />
      ) : (
        <Icon aria-hidden="true" className={cn("mt-0.5 size-5 shrink-0", className)} />
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className={cn("font-semibold", className)}>
          <span className="sr-only">{name}: </span>
          {t(word)}
        </p>
        <p className="text-fg-soft wrap-anywhere" lang={ours || found.ours ? undefined : "en"}>
          {ours ? t(ours) : found.message}
        </p>
        {found.suggestion ? (
          <p className="wrap-anywhere" lang={found.ours ? undefined : "en"}>
            {found.suggestion}
          </p>
        ) : null}
      </div>
      {fixable ? (
        <Button
          variant="secondary"
          loading={busy}
          disabled={disabled}
          onClick={onFix}
          aria-label={t("ads.fix.one", { name })}
          className="self-start"
          data-testid="fix"
        >
          {t("ads.fix")}
        </Button>
      ) : null}
    </li>
  );
}
