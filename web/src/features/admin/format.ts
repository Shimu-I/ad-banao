import { useTranslation } from "react-i18next";

import { formatDate } from "@/shared/lib/dates";

const STEPS: [unit: Intl.RelativeTimeFormatUnit, seconds: number][] = [
  ["day", 86_400],
  ["hour", 3600],
  ["minute", 60],
];
const WEEK = 7 * 86_400;

/** How long ago a moment was, such as "5 minutes ago"; after a week its date. */
export function formatAgo(moment: string, lang: string, now = Date.now()): string {
  const seconds = Math.max(0, (now - Date.parse(moment)) / 1000);
  if (seconds >= WEEK) return formatDate(moment, lang);
  const [unit, size] = STEPS.find((step) => seconds >= step[1]) ?? ["second", Infinity]; // under a minute: "now"
  return new Intl.RelativeTimeFormat(lang === "bn" ? "bn-BD" : "en-GB", { numeric: "auto" }).format(
    -Math.floor(seconds / size),
    unit,
  );
}

/** Numbers and times in the language of the page. */
export function useFormat() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const locale = lang === "bn" ? "bn-BD" : "en-GB";
  return {
    count: (value: number) => new Intl.NumberFormat(locale).format(value),
    /** A full hour of the day, such as "09:00". */
    hour: (hour: number) => {
      const twoDigits = new Intl.NumberFormat(locale, { minimumIntegerDigits: 2 });
      return `${twoDigits.format(hour)}:${twoDigits.format(0)}`;
    },
    /** A change against an earlier period, such as "+12%". */
    change: (percent: number) =>
      new Intl.NumberFormat(locale, { style: "percent", signDisplay: "exceptZero" }).format(percent / 100),
    /** A day of the API, which counts in UTC days, such as "14 Dec". */
    day: (day: string, withYear = false) =>
      new Intl.DateTimeFormat(locale, {
        day: "numeric",
        month: "short",
        year: withYear ? "numeric" : undefined,
        timeZone: "UTC",
      }).format(new Date(day)),
    date: (moment: string) => formatDate(moment, lang),
    ago: (moment: string | null) => (moment ? formatAgo(moment, lang) : t("admin.never")),
  };
}

/** Counts per hour of the day moved from UTC into another time zone, in whole hours. */
export function localHours(byHour: readonly { hour: number; count: number }[], offsetMinutes: number): number[] {
  const shift = Math.round(-offsetMinutes / 60);
  const hours = Array.from({ length: 24 }, () => 0);
  for (const { hour, count } of byHour) hours[(((hour + shift) % 24) + 24) % 24] += count;
  return hours;
}
