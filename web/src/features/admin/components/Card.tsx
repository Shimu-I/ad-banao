import { type ReactNode, useId } from "react";

import { cn } from "@/shared/lib/utils";

/** Props of {@link Card}. */
export interface CardProps {
  title: ReactNode;
  /** One sentence under the title. */
  lede?: ReactNode;
  /** A button beside the title. */
  action?: ReactNode;
  className?: string;
  children: ReactNode;
  "data-testid"?: string;
}

/** One part of an admin page, with its heading. */
export function Card({ title, lede, action, className, children, "data-testid": testId }: CardProps) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      data-testid={testId}
      className={cn("flex min-w-0 flex-col gap-4 rounded-card border border-line bg-surface p-4", className)}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id={id} className="text-lead font-semibold">
            {title}
          </h2>
          {lede ? <p className="text-caption text-fg-soft">{lede}</p> : null}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

/** One number with its name and a remark. */
export function Stat({
  label,
  value,
  note,
  "data-testid": testId,
}: {
  label: string;
  value: string;
  note?: ReactNode;
  "data-testid"?: string;
}) {
  return (
    <div className="flex flex-col rounded-card border border-line bg-surface p-4" data-testid={testId}>
      <dt className="text-caption font-medium text-fg-soft">{label}</dt>
      <dd className="text-title font-semibold">{value}</dd>
      {note ? <dd className="text-caption text-fg-soft">{note}</dd> : null}
    </div>
  );
}
