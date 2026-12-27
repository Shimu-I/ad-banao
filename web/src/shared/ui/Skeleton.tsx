import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

/** A grey shape where something will appear. Give it the size of the real thing with `className`. */
export function Skeleton({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={cn("h-4 w-full rounded-control bg-line motion-safe:animate-pulse", className)} />
  );
}

/** Wraps the {@link Skeleton} shapes of one part of the page and tells screen readers that it is loading. */
export function SkeletonGroup({ children, className }: { children: ReactNode; className?: string }) {
  const { t } = useTranslation();
  return (
    <div role="status" className={cn("flex flex-col gap-3", className)}>
      <span className="sr-only">{t("ui.loading")}</span>
      {children}
    </div>
  );
}
