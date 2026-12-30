import type { ComponentProps } from "react";

import { cn } from "@/shared/lib/utils";

/** The look of a link in running text; buttons that read as links use it too. */
export const linkStyles =
  "cursor-pointer font-semibold text-outline underline underline-offset-4 hover:text-fg disabled:cursor-default disabled:text-fg-soft disabled:no-underline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus";

/** A link in running text. */
export function TextLink({ className, children, ...rest }: ComponentProps<"a">) {
  return (
    <a {...rest} className={cn(linkStyles, className)}>
      {children}
    </a>
  );
}
