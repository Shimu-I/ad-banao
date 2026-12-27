import type { LucideIcon } from "lucide-react";

import { Button, type ButtonProps } from "./Button";

/** Props of {@link IconButton}. */
export interface IconButtonProps extends Omit<ButtonProps, "children" | "size" | "aria-label"> {
  /** What the button does, for people who cannot see the icon. */
  label: string;
  /** The picture on the button, from lucide-react. */
  icon: LucideIcon;
}

/** A square button that shows only an icon. Put a {@link Tooltip} around it when the icon is not obvious. */
export function IconButton({ label, icon: Icon, variant = "ghost", loading, ...rest }: IconButtonProps) {
  return (
    <Button {...rest} variant={variant} size="icon" loading={loading} aria-label={label}>
      {loading ? null : <Icon aria-hidden="true" className="size-5" />}
    </Button>
  );
}
