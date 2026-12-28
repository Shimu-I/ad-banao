import { type SubmitEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";
import { Button, Input } from "@/shared/ui";

import { isRange, type PeriodChoice, PERIODS, useOpen } from "../address";

/** Props of {@link PeriodPicker}. */
export interface PeriodPickerProps {
  value: PeriodChoice;
  /** Offers "All time" too. */
  withAll?: boolean;
  /** The address of the page with another period. */
  addressFor: (choice: PeriodChoice) => string;
}

const chip = (chosen: boolean) =>
  cn(
    "flex min-h-touch cursor-pointer items-center rounded-control border border-control px-3 font-medium hover:bg-sunken",
    "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus",
    chosen && "border-transparent bg-brand text-on-brand hover:bg-brand-strong",
  );

/** Chooses the days a page is about: a usual period, or a first and a last day. */
export function PeriodPicker({ value, withAll = false, addressFor }: PeriodPickerProps) {
  const { t } = useTranslation();
  const [asked, setAsked] = useState(false);
  const custom = value.period === "custom";
  const usual = PERIODS.filter((period) => period !== "custom");
  return (
    <div className="flex flex-col gap-4">
      <div role="group" aria-label={t("admin.period")} className="flex flex-wrap gap-2">
        {(withAll ? (["all", ...usual] as const) : usual).map((period) => (
          <a
            key={period}
            href={addressFor({ period })}
            aria-current={value.period === period ? "true" : undefined}
            data-testid={`period-${period}`}
            className={chip(value.period === period)}
          >
            {t(`admin.period.${period}`)}
          </a>
        ))}
        <button
          type="button"
          aria-expanded={custom || asked}
          data-testid="period-custom"
          className={chip(custom)}
          onClick={() => {
            setAsked(!asked);
          }}
        >
          {t("admin.period.custom")}
        </button>
      </div>
      {custom || asked ? (
        <Days key={`${value.start ?? ""}${value.end ?? ""}`} value={value} addressFor={addressFor} />
      ) : null}
    </div>
  );
}

function Days({ value, addressFor }: Pick<PeriodPickerProps, "value" | "addressFor">) {
  const { t } = useTranslation();
  const open = useOpen();
  const [start, setStart] = useState(value.start ?? "");
  const [end, setEnd] = useState(value.end ?? "");
  const [wrong, setWrong] = useState(false);
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    const fits = isRange(start, end);
    setWrong(!fits);
    if (fits) open(addressFor({ period: "custom", start, end }));
  };
  return (
    <form noValidate onSubmit={submit} className="flex flex-wrap items-start gap-3">
      <Input
        type="date"
        label={t("admin.period.from")}
        value={start}
        onChange={(event) => {
          setStart(event.target.value);
        }}
      />
      <div className="max-w-64">
        <Input
          type="date"
          label={t("admin.period.to")}
          value={end}
          error={wrong ? t("admin.period.wrong") : undefined}
          onChange={(event) => {
            setEnd(event.target.value);
          }}
        />
      </div>
      <Button type="submit" variant="secondary" className="sm:mt-8">
        {t("admin.period.apply")}
      </Button>
    </form>
  );
}
