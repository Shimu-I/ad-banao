import type { PeriodChoice } from "./address";
import type { Column } from "./components/ColumnChart";

/** The period of a page of numbers: those pages have no "all time". */
export const statsPeriod = ({ period, ...days }: PeriodChoice) => ({
  period: period === "all" ? ("30d" as const) : period,
  ...days,
});

/** Counts per day as columns of a chart. */
export const dayColumns = (
  points: readonly { date: string; count: number }[],
  name: (day: string, withYear?: boolean) => string,
): Column[] => points.map(({ date, count }) => ({ label: name(date), name: name(date, true), count }));
