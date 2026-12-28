import { type ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";
import { Button } from "@/shared/ui";

import { useFormat } from "../format";
import { Card } from "./Card";

/** One column of the chart. */
export interface Column {
  /** Its short name under the chart, such as "14 Dec". */
  label: string;
  /** Its full name, such as "14 Dec 2026". */
  name: string;
  count: number;
}

/** Props of {@link ColumnChart}. */
export interface ColumnChartProps {
  title: string;
  lede?: string;
  /** What the columns are, the heading of the table's first column. */
  of: string;
  columns: readonly Column[];
  /** A sentence under the chart. */
  note?: ReactNode;
}

/** About how many names fit under the chart on a phone. */
const NAMES = 6;

/** The top of the scale: 5, 10, 20, 50, 100, 200 and so on. */
export function scaleTop(most: number): number {
  let top = 5;
  for (let step = 0; top < most; step++) top *= step % 3 === 2 ? 2.5 : 2;
  return top;
}

/** Counts over time as columns. A column says its number when pointed at; the table has all of them. */
export function ColumnChart({ title, lede, of, columns, note }: ColumnChartProps) {
  const { t } = useTranslation();
  const [asTable, setAsTable] = useState(false);
  const empty = columns.every((column) => column.count === 0);

  return (
    <Card
      title={title}
      lede={lede}
      action={
        empty ? null : (
          <Button
            variant="ghost"
            aria-pressed={asTable}
            onClick={() => {
              setAsTable(!asTable);
            }}
          >
            {t("admin.asTable")}
          </Button>
        )
      }
    >
      {empty ? (
        <p className="text-fg-soft">{t("admin.noData")}</p>
      ) : asTable ? (
        <CountTable title={title} of={of} columns={columns} />
      ) : (
        <Plot title={title} columns={columns} />
      )}
      {note && !empty ? <p className="text-caption text-fg-soft">{note}</p> : null}
    </Card>
  );
}

function CountTable({ title, of, columns }: Pick<ColumnChartProps, "title" | "of" | "columns">) {
  const { t } = useTranslation();
  const { count } = useFormat();
  return (
    <div className="max-h-72 overflow-y-auto">
      <table aria-label={title} className="w-full text-left">
        <thead>
          <tr className="border-b border-line text-caption text-fg-soft">
            <th scope="col">{of}</th>
            <th scope="col" className="text-right">
              {t("admin.count")}
            </th>
          </tr>
        </thead>
        <tbody>
          {columns.map((column) => (
            <tr key={column.name} className="border-b border-line">
              <th scope="row" className="py-1 font-normal">
                {column.name}
              </th>
              <td className="text-right tabular-nums">{count(column.count)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Plot({ title, columns }: Pick<ColumnChartProps, "title" | "columns">) {
  const { count } = useFormat();
  const top = scaleTop(Math.max(...columns.map((column) => column.count)));
  const every = Math.ceil(columns.length / NAMES);
  return (
    <div
      role="img"
      aria-label={`${title}: ${columns.map((column) => `${column.name} ${count(column.count)}`).join(", ")}`}
      className="flex gap-2 text-caption text-fg-soft"
    >
      <div className="mt-8 flex h-40 flex-col justify-between text-right leading-none tabular-nums">
        <span>{count(top)}</span>
        <span>{count(0)}</span>
      </div>
      {/* Room above for the number that a column shows, because a scrolling box cuts off what sticks out. */}
      <div className="min-w-0 flex-1 overflow-x-auto pt-8">
        <div className="flex h-40 border-y border-line" style={{ minWidth: `${String(columns.length * 6)}px` }}>
          {columns.map((column, index) => (
            <div key={column.name} className="group relative flex flex-1 items-end justify-center hover:bg-sunken">
              <div
                className="w-3/4 max-w-6 rounded-t-sm bg-brand"
                style={{ height: `${String((column.count * 100) / top)}%`, minHeight: column.count ? 2 : 0 }}
              />
              <span
                className={cn(
                  "pointer-events-none absolute bottom-full z-10 mb-1 hidden rounded-control bg-fg px-2 py-0.5 whitespace-nowrap text-canvas group-hover:block",
                  index < columns.length / 3 ? "left-0" : index > (columns.length * 2) / 3 ? "right-0" : "",
                )}
              >
                <strong>{count(column.count)}</strong> {column.name}
              </span>
            </div>
          ))}
        </div>
        <div className="flex h-6 pt-1">
          {columns.map((column, index) => (
            <span
              key={column.name}
              // The first name starts at the edge; centred, a long one would be cut off there.
              className={cn("flex w-0 flex-1 whitespace-nowrap", index > 0 && "justify-center")}
            >
              {index % every === 0 ? column.label : null}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
