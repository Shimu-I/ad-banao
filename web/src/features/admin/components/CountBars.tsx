import { useFormat } from "../format";

/** Counts of a few named things, each with a bar as long as its share of the biggest. */
export function CountBars({
  rows,
  "data-testid": testId,
}: {
  rows: [name: string, count: number][];
  "data-testid"?: string;
}) {
  const { count } = useFormat();
  const most = Math.max(1, ...rows.map(([, value]) => value));
  return (
    <ul className="flex flex-col gap-3" data-testid={testId}>
      {rows.map(([name, value]) => (
        <li key={name} className="flex flex-col gap-1">
          <span className="flex justify-between gap-4">
            <span>{name}</span>
            <strong className="tabular-nums">{count(value)}</strong>
          </span>
          <span aria-hidden="true" className="h-2 rounded-r-sm bg-sunken">
            <span
              className="block h-full rounded-r-sm bg-brand"
              style={{ width: `${String((value * 100) / most)}%` }}
            />
          </span>
        </li>
      ))}
    </ul>
  );
}
