import type { ReactNode } from "react";

/** What GET /admin/analytics returns. */
export interface AnalyticsData {
  start: string;
  end: string;
  total_users: number;
  active_accounts: number;
  suspended_accounts: number;
  admins: number;
  total_ads: number;
  ads_in_period: number;
  creators: number;
  users_without_ads: number;
  avg_ads_per_creator: number;
  dau: number;
  wau: number;
  mau: number;
  new_active: number;
  returning_active: number;
  levels: { power: number; regular: number; signed_in_only: number; inactive: number };
  ads_per_day: Array<{ date: string; count: number }>;
  feature_use: Array<{ event_type: string; count: number }>;
  by_hour: Array<{ hour: number; count: number }>;
  top_creators: Array<{ user: { id: number; display_name: string; is_demo?: boolean }; ads: number }>;
}

type T = (key: string, vars?: Record<string, string>) => string;

const LEVELS = ["power", "regular", "signed_in_only", "inactive"] as const;

/** Hours of the day moved from UTC into the admin's own time zone (whole hours). */
export function localHours(byHour: AnalyticsData["by_hour"], offsetMinutes: number): number[] {
  const shift = Math.round(-offsetMinutes / 60);
  const out: number[] = Array.from({ length: 24 }, () => 0);
  for (const h of byHour) out[(((h.hour + shift) % 24) + 24) % 24] += h.count;
  return out;
}

const hourLabel = (h: number) => String(h).padStart(2, "0") + ":00";

/** The analytics part of the admin dashboard: platform health, engagement and usage patterns. */
export function AdminAnalytics({
  a,
  t,
  nf,
  adsChart,
  tzOffset = new Date().getTimezoneOffset(),
}: {
  a: AnalyticsData;
  t: T;
  nf: (n: number) => string;
  adsChart: ReactNode;
  tzOffset?: number;
}) {
  const levelTotal = LEVELS.reduce((s, k) => s + a.levels[k], 0);
  const pct = (n: number, of: number) => (of ? Math.round((n * 100) / of) : 0);
  const maxFeature = Math.max(1, ...a.feature_use.map((f) => f.count));
  const hours = localHours(a.by_hour, tzOffset);
  const maxHour = Math.max(...hours);
  const peak = maxHour > 0 ? hours.indexOf(maxHour) : -1;

  return (
    <section className="an" id="analytics" aria-labelledby="anTitle" data-testid="analytics">
      <div className="an-head">
        <h2 id="anTitle">{t("an.title")}</h2>
        <p>{t("an.sub")}</p>
      </div>

      <div className="an-kpis">
        <article className="card an-kpi" data-testid="an-total-ads">
          <span className="l">{t("an.totalAds")}</span>
          <b>{nf(a.total_ads)}</b>
          <small>{t("an.inPeriod", { n: nf(a.ads_in_period) })}</small>
        </article>
        <article className="card an-kpi">
          <span className="l">{t("an.perCreator")}</span>
          <b>{nf(a.avg_ads_per_creator)}</b>
          <small>{t("an.creators", { n: nf(a.creators) })}</small>
        </article>
        <article className="card an-kpi">
          <span className="l">{t("an.noAds")}</span>
          <b>{nf(a.users_without_ads)}</b>
          <small>{t("an.noAdsSub")}</small>
        </article>
        <article className="card an-kpi an-eng">
          <dl>
            <div>
              <dt>{t("an.dau")}</dt>
              <dd>{nf(a.dau)}</dd>
            </div>
            <div>
              <dt>{t("an.wau")}</dt>
              <dd>{nf(a.wau)}</dd>
            </div>
            <div>
              <dt>{t("an.mau")}</dt>
              <dd>{nf(a.mau)}</dd>
            </div>
          </dl>
          <small>{t("an.stick", { n: nf(pct(a.dau, a.mau)) })}</small>
        </article>
      </div>

      <div className="an-grid two">
        {adsChart}
        <section className="card an-card" aria-labelledby="anLevels">
          <h3 id="anLevels">{t("an.levels")}</h3>
          <p className="an-sub">{t("an.levelsSub")}</p>
          <div
            className="an-stack"
            role="img"
            aria-label={LEVELS.map((k) => t("lv." + k) + " " + a.levels[k]).join(", ")}
          >
            {LEVELS.map((k) =>
              a.levels[k] > 0 ? (
                <span key={k} className={"lv-" + k} style={{ flexGrow: a.levels[k] }} title={t("lv." + k)} />
              ) : null,
            )}
          </div>
          <ul className="an-legend">
            {LEVELS.map((k) => (
              <li key={k}>
                <i className={"lv-" + k} aria-hidden="true" />
                <span>{t("lv." + k)}</span>
                <b>{nf(a.levels[k])}</b>
                <em>{nf(pct(a.levels[k], levelTotal))}%</em>
              </li>
            ))}
          </ul>
          <p className="an-note">{t("an.newRet", { a: nf(a.new_active), b: nf(a.returning_active) })}</p>
        </section>
      </div>

      <div className="an-grid three">
        <section className="card an-card" aria-labelledby="anFeatures">
          <h3 id="anFeatures">{t("an.features")}</h3>
          <p className="an-sub">{t("an.featuresSub")}</p>
          <ul className="an-bars">
            {a.feature_use.map((f) => (
              <li key={f.event_type}>
                <span>{t("f." + f.event_type)}</span>
                <span className="track" aria-hidden="true">
                  <span style={{ width: (f.count * 100) / maxFeature + "%" }} />
                </span>
                <b>{nf(f.count)}</b>
              </li>
            ))}
          </ul>
        </section>

        <section className="card an-card" aria-labelledby="anHours">
          <h3 id="anHours">{t("an.hours")}</h3>
          <p className="an-sub">{t("an.hoursSub")}</p>
          {maxHour === 0 ? (
            <div className="empty">{t("noData")}</div>
          ) : (
            <>
              <div className="an-hours" role="img" aria-label={hours.map((n, h) => hourLabel(h) + " " + n).join(", ")}>
                {hours.map((n, h) => (
                  <span key={h} className={h === peak ? "peak" : undefined} title={hourLabel(h) + ": " + nf(n)}>
                    <i style={{ height: Math.max(n ? 4 : 0, (n * 100) / maxHour) + "%" }} />
                  </span>
                ))}
              </div>
              <div className="an-hours-x" aria-hidden="true">
                {[0, 6, 12, 18, 23].map((h) => (
                  <span key={h}>{hourLabel(h)}</span>
                ))}
              </div>
              <p className="an-note">{t("an.peak", { h: hourLabel(peak) })}</p>
            </>
          )}
        </section>

        <section className="card an-card topc" aria-labelledby="anCreators">
          <h3 id="anCreators">{t("an.creatorsTop")}</h3>
          {!a.top_creators.length ? (
            <div className="empty">{t("an.noCreators")}</div>
          ) : (
            <ol>
              {a.top_creators.map((c, i) => (
                <li key={c.user.id}>
                  <span className="rk">{nf(i + 1)}</span>
                  <span className="av" aria-hidden="true">
                    {(c.user.display_name || "?").trim().charAt(0).toUpperCase() || "?"}
                  </span>
                  <div>
                    <b>{c.user.display_name}</b>
                    <small>{t("an.adsN", { n: nf(c.ads) })}</small>
                  </div>
                  {c.user.is_demo ? <span className="badge demo">{t("demo")}</span> : null}
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </section>
  );
}
