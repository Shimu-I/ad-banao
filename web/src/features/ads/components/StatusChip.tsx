import { BadgeCheck, CircleCheck, CircleDashed, type LucideIcon, TriangleAlert } from "lucide-react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

import type { AdState } from "../api";

/** The states of an ad in the order of its life, each with its look and the key of its name. */
export const STATES: Record<AdState, { label: string; icon: LucideIcon; className: string }> = {
  draft: { label: "ads.draft", icon: CircleDashed, className: "bg-sunken text-fg" },
  needs_fix: { label: "ads.needs_fix", icon: TriangleAlert, className: "bg-warning-bg text-warning-fg" },
  verified: { label: "ads.verified", icon: CircleCheck, className: "bg-sunken text-outline" },
  approved: { label: "ads.approved", icon: BadgeCheck, className: "bg-success-bg text-success-fg" },
};

/** Whether a text, such as one from the address bar, names a state. */
export const isState = (text: unknown): text is AdState => typeof text === "string" && Object.hasOwn(STATES, text);

/** Says where an ad is in its life, in words, colour and icon. */
export function StatusChip({ status }: { status: string }) {
  const { t } = useTranslation();
  const { label, icon: Icon, className } = STATES[isState(status) ? status : "draft"];
  return (
    <span
      data-testid="ad-status"
      data-status={status}
      className={cn(
        "inline-flex items-center gap-1 self-start rounded-control px-2 py-0.5 text-caption font-medium",
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-4 shrink-0" />
      {t(label)}
    </span>
  );
}
