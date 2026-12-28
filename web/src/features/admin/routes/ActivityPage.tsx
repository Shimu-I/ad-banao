import { useTranslation } from "react-i18next";

import { buttonStyles, EmptyState, Select } from "@/shared/ui";

import { activityFiltersOf, addressOf, GROUPS, useAddressQuery, useOpen } from "../address";
import { exportActivity, useActivity, useUser } from "../api";
import { AdminPage } from "../components/AdminPage";
import { EventList } from "../components/EventList";
import { ExportButton } from "../components/ExportButton";
import { Loaded } from "../components/Loaded";
import { Pager } from "../components/Pager";
import { PeriodPicker } from "../components/PeriodPicker";

/** The activity log at /next/admin/activity: who did what, by period, kind and person. */
export function ActivityPage() {
  const { t } = useTranslation();
  const open = useOpen();
  const filters = activityFiltersOf(useAddressQuery());
  const { group, user_id, period, start, end } = filters;
  const activity = useActivity(filters);
  const person = useUser(user_id).data;
  return (
    <AdminPage
      title={t("admin.activity")}
      actions={
        <ExportButton
          label={t("admin.exportActivity")}
          load={() => exportActivity(filters)}
          fileName="adbanao-activity.csv"
          data-testid="export-activity"
        />
      }
    >
      <PeriodPicker
        value={{ period, start, end }}
        withAll
        addressFor={(choice) => addressOf("activity", { group, user_id, ...choice })}
      />
      <div className="flex flex-wrap items-end gap-4">
        <div className="w-full sm:w-64">
          <Select
            label={t("admin.group")}
            value={group}
            data-testid="filter-group"
            onChange={(event) => {
              open(addressOf("activity", { ...filters, group: event.target.value, page: 1 }));
            }}
          >
            {GROUPS.map((name) => (
              <option key={name} value={name}>
                {t(`admin.group.${name}`)}
              </option>
            ))}
          </Select>
        </div>
        {user_id ? (
          <p className="flex flex-wrap items-center gap-2" data-testid="only-user">
            {t("admin.onlyUser", { n: person?.display_name ?? `#${String(user_id)}` })}
            <a
              href={addressOf("activity", { ...filters, user_id: undefined, page: 1 })}
              className={buttonStyles({ variant: "ghost" })}
            >
              {t("admin.showAll")}
            </a>
          </p>
        ) : null}
      </div>
      <Loaded query={activity}>
        {(data) =>
          data.items.length ? (
            <>
              <EventList events={data.items} withUser />
              <Pager data={data} addressFor={(page) => addressOf("activity", { ...filters, page })} />
            </>
          ) : (
            <EmptyState title={t("admin.noEvents")} description={t("admin.noEventsText")} />
          )
        }
      </Loaded>
    </AdminPage>
  );
}
