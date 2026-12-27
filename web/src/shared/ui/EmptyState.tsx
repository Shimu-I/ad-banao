import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/** Props of {@link EmptyState}. */
export interface EmptyStateProps {
  /** What is not there yet. */
  title: ReactNode;
  /** What to do next, in one sentence. */
  description: ReactNode;
  icon?: LucideIcon;
  /** The button or link that does it. */
  action?: ReactNode;
}

/** Shown in place of a list with nothing in it. It always says what to do next. */
export function EmptyState({ title, description, icon: Icon, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-card border border-dashed border-control p-8 text-center font-sans">
      {Icon ? <Icon aria-hidden="true" className="size-10 text-fg-soft" /> : null}
      <h2 className="text-heading font-semibold text-fg">{title}</h2>
      <p className="max-w-prose text-body text-fg-soft">{description}</p>
      {action ? <div className="mt-3">{action}</div> : null}
    </div>
  );
}
