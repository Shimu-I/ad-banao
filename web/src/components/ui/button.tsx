import { cva, type VariantProps } from "class-variance-authority";
import type { ButtonHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

/** Also used on links: <a className={buttonVariants({ variant: "outline" })}>. */
export const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-xl border-[1.5px] font-semibold leading-tight transition focus-visible:outline-2 disabled:pointer-events-none disabled:opacity-60",
  {
    variants: {
      variant: {
        default:
          "border-brand bg-brand text-brand-ink shadow-[0_10px_20px_-12px_var(--brand)] hover:-translate-y-px",
        outline: "border-outline bg-transparent text-outline hover:bg-outline/10",
        ghost: "border-transparent bg-transparent text-fg hover:bg-fg/5",
      },
      size: {
        default: "px-5 py-3 text-base",
        sm: "px-3.5 py-2 text-sm",
        icon: "size-10 p-0",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants>;

export function Button({ className, variant, size, type = "button", ...props }: ButtonProps) {
  return <button type={type} className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
