import { type LucideIcon, LogIn, Megaphone, Pencil, Shield, TriangleAlert } from "lucide-react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

import type { ActivityEvent } from "../api";
import { useFormat } from "../format";

const REFUSED = /failed|blocked|limited|suspended/;

function iconOf(type: string): LucideIcon {
  if (REFUSED.test(type)) return TriangleAlert;
  if (type.startsWith("admin_")) return Shield;
  if (/^(login|logout|signup)$/.test(type)) return LogIn;
  return type.startsWith("ad_") ? Megaphone : Pencil;
}

/** Lines of the activity log, newest first. */
export function EventList({ events, withUser = false }: { events: readonly ActivityEvent[]; withUser?: boolean }) {
  const { t } = useTranslation();
  const { ago, date } = useFormat();
  return (
    <ul className="flex flex-col divide-y divide-line">
      {events.map((event) => {
        const Icon = iconOf(event.event_type);
        return (
          <li key={event.id} className="flex items-start gap-3 py-3" data-testid="event" data-event={event.event_type}>
            <Icon
              aria-hidden="true"
              className={cn("mt-1 size-5 shrink-0", REFUSED.test(event.event_type) ? "text-error-fg" : "text-outline")}
            />
            <div className="flex min-w-0 flex-1 flex-col wrap-anywhere">
              {withUser ? <strong>{event.user?.display_name ?? t("admin.unknownUser")}</strong> : null}
              <span>
                {t(`admin.event.${event.event_type}`, { defaultValue: event.event_type.replaceAll("_", " ") })}
                {event.detail ? ` – ${event.detail}` : ""}
                {event.actor ? ` (${t("admin.by", { n: event.actor.display_name })})` : ""}
              </span>
            </div>
            <time
              dateTime={event.created_at}
              title={date(event.created_at)}
              className="shrink-0 text-caption text-fg-soft"
            >
              {ago(event.created_at)}
            </time>
          </li>
        );
      })}
    </ul>
  );
}
