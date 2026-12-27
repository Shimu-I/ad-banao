import { cva, type VariantProps } from "class-variance-authority";
import { LoaderCircle } from "lucide-react";
import type { ComponentProps } from "react";

import { cn } from "@/shared/lib/utils";

/** The look of a button. Use it on a link that should look like one; for everything else use {@link Button}. */
export const buttonStyles = cva(
  [
    "inline-flex min-h-touch cursor-pointer items-center justify-center gap-2 rounded-control border border-transparent",
    "font-sans font-semibold motion-safe:transition-colors",
    "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus",
    "disabled:cursor-not-allowed disabled:opacity-60 aria-disabled:cursor-progress aria-disabled:opacity-60",
  ],
  {
    variants: {
      variant: {
        primary: "bg-brand text-on-brand hover:bg-brand-strong",
        secondary: "border-control bg-surface text-fg hover:bg-sunken",
        ghost: "bg-transparent text-outline hover:bg-sunken",
        danger: "bg-danger text-on-danger hover:bg-danger-strong",
      },
      size: {
        md: "px-4 text-body",
        lg: "px-6 py-3 text-lead",
        icon: "size-touch p-0",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

/** Props of {@link Button}: those of a `<button>`, a look and a busy state. */
export interface ButtonProps extends ComponentProps<"button">, VariantProps<typeof buttonStyles> {
  /** The work it started is still running: shows a spinner and ignores clicks, but keeps the keyboard focus. */
  loading?: boolean;
}

/** A button. It does not send a form unless `type="submit"` is given. One `primary` button per screen. */
export function Button({
  variant,
  size,
  loading = false,
  type = "button",
  className,
  onClick,
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      {...rest}
      type={type}
      className={cn(buttonStyles({ variant, size }), className)}
      aria-busy={loading || undefined}
      aria-disabled={loading || rest["aria-disabled"]}
      onClick={(event) => {
        if (loading)
          event.preventDefault(); // also stops a submit button from sending the form twice
        else onClick?.(event);
      }}
    >
      {loading ? <LoaderCircle aria-hidden="true" className="size-5 motion-safe:animate-spin" /> : null}
      {children}
    </button>
  );
}
