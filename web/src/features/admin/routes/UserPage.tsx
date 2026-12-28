import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";
import { useTranslation } from "react-i18next";

import { meQuery } from "@/features/auth";
import { ApiError } from "@/shared/api/client";
import { EmptyState, Notice } from "@/shared/ui";

import { addressOf, useAddressQuery, userFiltersOf } from "../address";
import { type UserDetail, useUser } from "../api";
import { AdminPage } from "../components/AdminPage";
import { AccountBadges, AccountStatus, Badge } from "../components/Badge";
import { Card, Stat } from "../components/Card";
import { CountBars } from "../components/CountBars";
import { EventList } from "../components/EventList";
import { Loaded } from "../components/Loaded";
import { UserActions } from "../components/UserActions";
import { UserContent } from "../components/UserContent";
import { useFormat } from "../format";

/** The page of one user at /next/admin/users/7: who they are, what they made, and what an admin can do. */
export function UserPage() {
  const { t } = useTranslation();
  const id = Number(useParams({ strict: false, select: (params) => (params as { userId?: string }).userId }));
  const real = Number.isSafeInteger(id) && id > 0;
  const user = useUser(real ? id : undefined);
  // The address keeps the filters of the list, so the way back leads to the same rows.
  const list = addressOf("users", userFiltersOf(useAddressQuery()));
  const missing = !real || (user.error instanceof ApiError && user.error.status === 404);
  return (
    <AdminPage title={user.data?.display_name ?? t("admin.user.details")} lede={user.data?.email}>
      <a
        href={list}
        className="flex min-h-touch items-center gap-2 self-start font-medium text-outline hover:underline"
        data-testid="panel-close"
      >
        <ArrowLeft aria-hidden="true" className="size-5" />
        {t("admin.user.back")}
      </a>
      {missing ? (
        <EmptyState title={t("admin.user.missing")} description={t("admin.user.missingText")} />
      ) : (
        <Loaded query={user}>{(data) => <Details key={data.id} user={data} />}</Loaded>
      )}
    </AdminPage>
  );
}

function Details({ user }: { user: UserDetail }) {
  const { t } = useTranslation();
  const { count, date, ago } = useFormat();
  const self = useQuery(meQuery).data?.id === user.id;
  const facts = [
    ["admin.user.business", user.business_name],
    ["admin.user.phone", user.phone],
    ["admin.language", user.language === "bn" ? "বাংলা" : "English"],
    ["admin.user.sessions", count(user.open_sessions)],
    ...(user.role === "admin"
      ? [["admin.user.secret", t(user.has_secret_word ? "admin.user.secretSet" : "admin.user.secretNotSet")]]
      : []),
  ] as [string, string | null][];
  return (
    <>
      <div className="flex flex-wrap gap-2">
        <AccountStatus active={user.is_active} />
        <AccountBadges user={user} />
        {self ? <Badge>{t("admin.you")}</Badge> : null}
      </div>
      {user.is_active ? null : (
        <Notice tone="error" data-testid="suspended-note">
          {t("admin.user.suspended", {
            d: user.suspended_at ? date(user.suspended_at) : "–",
            r: user.suspended_reason ?? t("admin.user.noReason"),
          })}
        </Notice>
      )}
      <UserActions user={user} self={self} />
      <dl className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <Stat label={t("admin.adCount")} value={count(user.ads)} />
        <Stat label={t("admin.products")} value={count(user.products)} />
        <Stat label={t("admin.brands")} value={count(user.brands)} />
        <Stat label={t("admin.signIns")} value={count(user.sign_ins)} />
        <Stat label={t("admin.joined")} value={date(user.created_at)} />
        <Stat label={t("admin.lastActive")} value={ago(user.last_active)} />
      </dl>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Card title={t("admin.user.details")}>
          <dl className="grid grid-cols-2 gap-2">
            {facts.map(([name, value]) => (
              <div key={name} className="contents">
                <dt className="text-fg-soft">{t(name)}</dt>
                <dd className="wrap-anywhere">{value ?? "–"}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <Card title={t("admin.user.usage")}>
          {user.usage.length ? (
            <CountBars
              rows={user.usage.map(({ event_type, count: uses }) => [t(`admin.feature.${event_type}`), uses])}
              data-testid="user-usage"
            />
          ) : (
            <p className="text-fg-soft">{t("admin.user.noUsage")}</p>
          )}
        </Card>
      </div>
      <UserContent userId={user.id} />
      <Card title={t("admin.user.recent")}>
        {user.recent_events.length ? (
          <EventList events={user.recent_events} />
        ) : (
          <p className="text-fg-soft">{t("admin.noEvents")}</p>
        )}
        <a
          href={addressOf("activity", { user_id: user.id })}
          className="flex min-h-touch items-center self-start font-medium text-outline hover:underline"
        >
          {t("admin.user.allActivity")}
        </a>
      </Card>
    </>
  );
}
