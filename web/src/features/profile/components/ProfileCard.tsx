import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/shared/lib/utils";

/** Props of {@link ProfileCard}. */
export interface ProfileCardProps {
  icon: LucideIcon;
  title: ReactNode;
  /** One sentence under the title. */
  lede: ReactNode;
  className?: string;
  children: ReactNode;
  "data-testid"?: string;
}

/** One part of the profile page: a picture, a title and what the person can do there. */
export function ProfileCard({ icon: Icon, title, lede, className, children, "data-testid": testId }: ProfileCardProps) {
  return (
    <section
      data-testid={testId}
      className={cn("flex flex-col gap-5 rounded-card border border-line bg-surface p-5 shadow-raised", className)}
    >
      <div className="flex items-center gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-control bg-success-bg text-success-fg">
          <Icon aria-hidden="true" className="size-5" />
        </span>
        <div>
          <h2 className="text-heading font-semibold">{title}</h2>
          <p className="text-caption text-fg-soft">{lede}</p>
        </div>
      </div>
      {children}
    </section>
  );
}
