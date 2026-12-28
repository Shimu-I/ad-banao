import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, EmptyState, Notice, Select, Textarea, useToast } from "@/shared/ui";

import { addressOf, useAddressQuery, useOpen } from "../address";
import { type Report, type ReportStatus, useReports, useResolveReport } from "../api";
import { AdminPage } from "../components/AdminPage";
import { Loaded } from "../components/Loaded";
import { MoreButton } from "../components/MoreButton";
import { useFormat } from "../format";

const STATUSES: ReportStatus[] = ["open", "resolved", "all"];
const MAX_REPLY = 1000;

/** Problem reports at /next/admin/reports: read each one, answer it and close it. */
export function ReportsPage() {
  const { t } = useTranslation();
  const { count } = useFormat();
  const open = useOpen();
  const query = useAddressQuery();
  // "all" is written out in this address, because leaving it out means the open ones.
  const status = STATUSES.find((name) => name === (query.get("show") ?? "")) ?? "open";
  const reports = useReports(status);
  const waiting = reports.data?.pages[0].open ?? 0;
  return (
    <AdminPage title={t("admin.report.title")} lede={t("admin.report.text")}>
      <div className="w-full sm:w-64">
        <Select
          label={t("admin.report.show")}
          value={status}
          data-testid="reports-filter"
          onChange={(event) => {
            const show = event.target.value;
            open(addressOf("reports") + (show === "open" ? "" : `?show=${show}`));
          }}
        >
          {STATUSES.map((name) => (
            <option key={name} value={name}>
              {t(`admin.report.${name}`, { n: count(waiting) })}
            </option>
          ))}
        </Select>
      </div>
      <Loaded query={reports}>
        {({ pages }) =>
          pages[0].items.length ? (
            <ul className="flex flex-col gap-4">
              {pages
                .flatMap(({ items }) => items)
                .map((report) => (
                  <ReportCard key={report.id} report={report} />
                ))}
            </ul>
          ) : (
            <EmptyState title={t("admin.report.none")} description={t("admin.report.noneText")} />
          )
        }
      </Loaded>
      <MoreButton list={reports} />
    </AdminPage>
  );
}

function ReportCard({ report }: { report: Report }) {
  const { t } = useTranslation();
  const { ago } = useFormat();
  const name = report.display_name ?? t("admin.report.deleted");
  return (
    <li className="flex flex-col gap-3 rounded-card border border-line bg-surface p-4" data-testid="report">
      <div className="flex flex-wrap items-baseline gap-x-3">
        {report.user_id === null ? (
          <strong>{name}</strong>
        ) : (
          <a
            href={addressOf(`users/${String(report.user_id)}`)}
            className="font-semibold text-outline wrap-anywhere hover:underline"
          >
            {name}
          </a>
        )}
        <span className="text-caption wrap-anywhere text-fg-soft">{report.email}</span>
        <span className="ml-auto text-caption text-fg-soft">{ago(report.created_at)}</span>
      </div>
      <p className="wrap-anywhere whitespace-pre-wrap">{report.message}</p>
      {report.status === "resolved" ? (
        <p className="rounded-control bg-sunken p-3 wrap-anywhere whitespace-pre-wrap">
          <strong>{t("admin.report.answered")}</strong> {report.reply ?? t("admin.report.noReply")}
        </p>
      ) : (
        <Answer id={report.id} />
      )}
    </li>
  );
}

function Answer({ id }: { id: number }) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const resolve = useResolveReport(id);
  const [reply, setReply] = useState("");
  return (
    <>
      <Textarea
        label={t("admin.report.reply")}
        maxLength={MAX_REPLY}
        value={reply}
        data-testid="report-reply"
        onChange={(event) => {
          setReply(event.target.value);
        }}
      />
      <Notice tone="error">{errorText(resolve.error)}</Notice>
      <Button
        variant="secondary"
        className="self-start"
        loading={resolve.isPending}
        data-testid="report-resolve"
        onClick={() => {
          resolve.mutate(reply.trim(), {
            onSuccess: () => {
              toast(t("admin.report.done"), "success");
            },
          });
        }}
      >
        {t("admin.report.resolve")}
      </Button>
    </>
  );
}
