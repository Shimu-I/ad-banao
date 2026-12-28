import { useTranslation } from "react-i18next";

import { addressOf, periodOf, useAddressQuery } from "../address";
import { type Analytics, useAnalytics } from "../api";
import { AdminPage } from "../components/AdminPage";
import { Card, Stat } from "../components/Card";
import { ColumnChart } from "../components/ColumnChart";
import { CountBars } from "../components/CountBars";
import { Loaded } from "../components/Loaded";
import { PeriodPicker } from "../components/PeriodPicker";
import { Ranking } from "../components/Ranking";
import { localHours, useFormat } from "../format";
import { dayColumns, statsPeriod } from "../stats";

const LEVELS = ["power", "regular", "signed_in_only", "inactive"] as const;

/** The analytics at /next/admin/analytics: how many ads are made, and how and when people use the app. */
export function AnalyticsPage() {
  const { t } = useTranslation();
  const period = statsPeriod(periodOf(useAddressQuery(), "30d"));
  return (
    <AdminPage title={t("admin.analytics")}>
      <PeriodPicker value={period} addressFor={(choice) => addressOf("analytics", choice)} />
      <Loaded query={useAnalytics(period)}>{(data) => <Numbers data={data} />}</Loaded>
    </AdminPage>
  );
}

function Numbers({ data }: { data: Analytics }) {
  const { t } = useTranslation();
  const { count, day, hour } = useFormat();
  const hours = localHours(data.by_hour, new Date().getTimezoneOffset());
  const busiest = hours.indexOf(Math.max(...hours));
  const daily = data.mau ? Math.round((data.dau * 100) / data.mau) : 0;
  return (
    <>
      <p className="text-caption text-fg-soft">
        {t("admin.period.range", { a: day(data.start, true), b: day(data.end, true) })}
      </p>
      <dl className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <Stat
          label={t("admin.analytics.totalAds")}
          value={count(data.total_ads)}
          note={t("admin.analytics.inPeriod", { n: count(data.ads_in_period) })}
          data-testid="stat-total-ads"
        />
        <Stat
          label={t("admin.analytics.perCreator")}
          value={count(data.avg_ads_per_creator)}
          note={t("admin.analytics.creators", { n: count(data.creators) })}
        />
        <Stat
          label={t("admin.analytics.noAds")}
          value={count(data.users_without_ads)}
          note={t("admin.analytics.noAdsSub")}
        />
        <Stat
          label={t("admin.analytics.dau")}
          value={count(data.dau)}
          note={t("admin.analytics.stick", { n: count(daily) })}
        />
        <Stat label={t("admin.analytics.wau")} value={count(data.wau)} />
        <Stat label={t("admin.analytics.mau")} value={count(data.mau)} />
      </dl>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <ColumnChart
          title={t("admin.analytics.adsDay")}
          of={t("admin.date")}
          columns={dayColumns(data.ads_per_day, day)}
        />
        <ColumnChart
          title={t("admin.analytics.hours")}
          lede={t("admin.analytics.hoursSub")}
          of={t("admin.hour")}
          columns={hours.map((value, index) => ({ label: hour(index), name: hour(index), count: value }))}
          note={t("admin.analytics.peak", { h: hour(busiest) })}
        />
        <Card title={t("admin.analytics.levels")} lede={t("admin.analytics.levelsSub")}>
          <CountBars rows={LEVELS.map((level) => [t(`admin.level.${level}`), data.levels[level]])} />
          <p className="text-caption text-fg-soft">
            {t("admin.analytics.newRet", { a: count(data.new_active), b: count(data.returning_active) })}
          </p>
        </Card>
        <Card title={t("admin.analytics.features")} lede={t("admin.analytics.featuresSub")}>
          <CountBars
            rows={data.feature_use.map(({ event_type, count: uses }) => [t(`admin.feature.${event_type}`), uses])}
          />
        </Card>
        <Card title={t("admin.analytics.creatorsTop")}>
          {data.top_creators.length ? (
            <Ranking
              rows={data.top_creators.map(({ user, ads }) => ({
                user,
                text: t("admin.analytics.adsN", { n: count(ads) }),
              }))}
            />
          ) : (
            <p className="text-fg-soft">{t("admin.analytics.noCreators")}</p>
          )}
        </Card>
      </div>
    </>
  );
}
