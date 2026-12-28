import { useTranslation } from "react-i18next";

import { addressOf, periodOf, useAddressQuery } from "../address";
import { type Overview, useAnalytics, useOverview } from "../api";
import { AdminPage } from "../components/AdminPage";
import { Card, Stat } from "../components/Card";
import { ColumnChart } from "../components/ColumnChart";
import { Loaded } from "../components/Loaded";
import { PeriodPicker } from "../components/PeriodPicker";
import { Ranking } from "../components/Ranking";
import { dayColumns, statsPeriod } from "../stats";
import { useFormat } from "../format";

const STATS = [
  ["total_users", "admin.total"],
  ["new_signups", "admin.signups"],
  ["active_users", "admin.active"],
  ["sign_ins", "admin.signIns"],
  ["ads_created", "admin.ads"],
] as const;

/** The first admin page at /next/admin: users, sign-ups and activity of a period. */
export function OverviewPage() {
  const { t } = useTranslation();
  const period = statsPeriod(periodOf(useAddressQuery(), "7d"));
  const overview = useOverview(period);
  return (
    <AdminPage title={t("admin.overview")}>
      <PeriodPicker value={period} addressFor={(choice) => addressOf("", choice)} />
      <Loaded query={overview}>{(data) => <Numbers data={data} period={period} />}</Loaded>
    </AdminPage>
  );
}

function Numbers({ data, period }: { data: Overview; period: ReturnType<typeof statsPeriod> }) {
  const { t } = useTranslation();
  const { count, change, day } = useFormat();
  const accounts = useAnalytics(period).data;
  return (
    <>
      <p className="text-caption text-fg-soft">
        {t("admin.period.range", { a: day(data.start, true), b: day(data.end, true) })}
      </p>
      <dl className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        {STATS.map(([name, label]) => {
          const { value, change_pct: percent } = data[name];
          return (
            <Stat
              key={name}
              label={t(label)}
              value={count(value)}
              note={percent === null ? t("admin.noCompare") : `${change(percent)} ${t("admin.vs")}`}
              data-testid={`stat-${name}`}
            />
          );
        })}
        {accounts ? (
          <Stat
            label={t("admin.suspendedAccounts")}
            value={count(accounts.suspended_accounts)}
            note={t("admin.suspendedOf", { n: count(accounts.total_users) })}
            data-testid="stat-suspended"
          />
        ) : null}
      </dl>
      <div className="grid gap-6 lg:grid-cols-2">
        <ColumnChart
          title={t("admin.signupsPerDay")}
          of={t("admin.date")}
          columns={dayColumns(data.signups_per_day, day)}
        />
        <ColumnChart
          title={t("admin.activePerDay")}
          of={t("admin.date")}
          columns={dayColumns(data.active_per_day, day)}
        />
      </div>
      <Card title={t("admin.topUsers")}>
        {data.top_users.length ? (
          <Ranking
            rows={data.top_users.map(({ user, sign_ins, actions }) => ({
              user,
              text: t("admin.topUser", { s: count(sign_ins), a: count(actions) }),
            }))}
          />
        ) : (
          <p className="text-fg-soft">{t("admin.noTop")}</p>
        )}
      </Card>
    </>
  );
}
