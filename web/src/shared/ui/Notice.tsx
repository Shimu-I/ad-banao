import { CircleAlert, Info } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/shared/lib/utils";

/** Props of {@link Notice}. */
export interface NoticeProps {
  /** `error` when something was refused; it is read out at once. */
  tone: "error" | "info";
  children: ReactNode;
  "data-testid"?: string;
}

/** A message about a whole form, above its button. Nothing is shown while it is empty. */
export function Notice({ tone, children, "data-testid": testId }: NoticeProps) {
  const Icon = tone === "error" ? CircleAlert : Info;
  return (
    <div role={tone === "error" ? "alert" : "status"} className="empty:absolute">
      {children ? (
        <p
          className={cn(
            "flex items-start gap-2 rounded-control p-3",
            tone === "error" ? "bg-error-bg text-error-fg" : "bg-sunken text-fg",
          )}
        >
          <Icon aria-hidden="true" className="mt-0.5 size-5 shrink-0" />
          <span data-testid={testId}>{children}</span>
        </p>
      ) : null}
    </div>
  );
}
