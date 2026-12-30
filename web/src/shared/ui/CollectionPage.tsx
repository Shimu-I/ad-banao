import type { UseMutationResult, UseQueryResult } from "@tanstack/react-query";
import { Archive, ArchiveRestore, ImageOff, Pencil, Plus } from "lucide-react";
import { type ReactNode, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { Archivable } from "@/shared/api/collection";
import { useErrorText } from "@/shared/lib/useErrorText";
import { usePageTitle } from "@/shared/lib/usePageTitle";

import { Button } from "./Button";
import { Checkbox } from "./Checkbox";
import { EmptyState } from "./EmptyState";
import { ErrorState } from "./ErrorState";
import { Skeleton, SkeletonGroup } from "./Skeleton";
import { useToast } from "./Toast";

/** A record that {@link CollectionPage} can list. */
export interface CollectionRow extends Archivable {
  name: string;
}

/** Props of {@link CollectionPage}. */
export interface CollectionPageProps<Row extends CollectionRow> {
  title: string;
  /** One sentence under the title. */
  lede: string;
  /** Every record, the archived ones too. */
  rows: Pick<UseQueryResult<Row[]>, "data" | "error" | "isFetching"> & { refetch: () => Promise<unknown> };
  /** The words on the button that opens an empty form. */
  addLabel: string;
  /** Said while there is nothing to list. */
  empty: { title: string; description: string };
  /** Something that has to be done before a record can be added: it takes the place of the button. */
  instead?: ReactNode;
  /** The address of a record's picture; null when it has none. Left out for records that never have one. */
  picture?: (row: Row) => string | null;
  /** What a card says under the name. */
  details: (row: Row) => ReactNode;
  /** The form for a record, or for a new one when it is null. */
  form: (row: Row | null, close: () => void) => ReactNode;
  archive: UseMutationResult<Row, Error, Row>;
  restore: UseMutationResult<Row, Error, Row>;
  /** Why the server would not restore a record (409), in the page's words. */
  restoreRefused: (row: Row) => string;
}

/** A page that lists one kind of record, with the form to add and change them, and archive and restore. */
export function CollectionPage<Row extends CollectionRow>({
  title,
  lede,
  rows,
  addLabel,
  empty,
  instead,
  picture,
  details,
  form,
  archive,
  restore,
  restoreRefused,
}: CollectionPageProps<Row>) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const heading = useRef<HTMLHeadingElement>(null);
  const [showArchived, setShowArchived] = useState(false);
  /** The open form: of a record, of a new one (null), or none. */
  const [open, setOpen] = useState<{ row: Row | null } | null>(null);
  usePageTitle(`AdBanao – ${title}`);

  const close = () => {
    setOpen(null);
  };
  const put = (row: Row) => {
    heading.current?.focus({ preventScroll: true }); // the button that had the focus goes away with the card
    archive.mutate(row, {
      onSuccess: () => {
        toast(t("list.archived", { name: row.name }), "success");
      },
      onError: (error) => {
        toast(errorText(error), "error");
      },
    });
  };
  const bringBack = (row: Row) => {
    restore.mutate(row, {
      onSuccess: () => {
        toast(t("list.restored", { name: row.name }), "success");
      },
      onError: (error) => {
        toast("status" in error && error.status === 409 ? restoreRefused(row) : errorText(error), "error");
      },
    });
  };

  const shown = rows.data?.filter((row) => showArchived || !row.is_archived);
  const add = instead ?? (
    <Button
      data-testid="record-add"
      onClick={() => {
        setOpen({ row: null });
      }}
    >
      <Plus aria-hidden="true" className="size-5" />
      {addLabel}
    </Button>
  );

  let list: ReactNode;
  if (!shown)
    list = rows.error ? (
      <ErrorState error={rows.error} onRetry={() => void rows.refetch()} retrying={rows.isFetching} />
    ) : (
      <SkeletonGroup className="sk-grid grid sm:grid-cols-2 lg:grid-cols-3">
        {["one", "two", "three"].map((key) => (
          <Skeleton key={key} className="h-44 rounded-card" />
        ))}
      </SkeletonGroup>
    );
  else if (shown.length === 0) list = <EmptyState {...empty} action={add} />;
  else
    list = (
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((row) => (
          <Card
            key={row.id}
            row={row}
            picture={picture?.(row)}
            restoring={restore.isPending && restore.variables.id === row.id}
            onEdit={() => {
              setOpen({ row });
            }}
            onArchive={() => {
              put(row);
            }}
            onRestore={() => {
              bringBack(row);
            }}
          >
            {details(row)}
          </Card>
        ))}
      </ul>
    );

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8" data-testid="collection">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 ref={heading} tabIndex={-1} className="text-title font-semibold outline-none">
            {title}
          </h1>
          <p className="text-fg-soft">{lede}</p>
        </div>
        {shown?.length ? add : null}
      </div>
      {rows.data?.some((row) => row.is_archived) ? (
        <Checkbox
          label={t("list.showArchived")}
          checked={showArchived}
          onChange={(event) => {
            setShowArchived(event.target.checked);
          }}
          data-testid="show-archived"
        />
      ) : null}
      {list}
      {open ? form(open.row, close) : null}
    </main>
  );
}

interface CardProps {
  row: CollectionRow;
  /** Undefined for records that never have a picture. */
  picture: string | null | undefined;
  restoring: boolean;
  onEdit: () => void;
  onArchive: () => void;
  onRestore: () => void;
  children: ReactNode;
}

function Card({ row, picture, restoring, onEdit, onArchive, onRestore, children }: CardProps) {
  const { t } = useTranslation();
  const { name } = row;
  return (
    <li
      data-testid="record-card"
      className="flex flex-col justify-between gap-3 rounded-card border border-line bg-surface p-4"
    >
      <div className="flex gap-4">
        {picture === undefined ? null : (
          <div className="flex size-20 shrink-0 items-center justify-center overflow-hidden rounded-control bg-sunken">
            {picture ? (
              <img src={picture} alt="" loading="lazy" className="size-full object-contain" />
            ) : (
              <ImageOff aria-hidden="true" className="size-6 text-fg-soft" />
            )}
          </div>
        )}
        <div className="flex min-w-0 flex-col gap-1">
          <h2 className="text-lead font-semibold break-words" data-testid="record-name">
            {name}
          </h2>
          {row.is_archived ? (
            <p className="self-start rounded-control bg-warning-bg px-2 text-caption font-medium text-warning-fg">
              {t("list.isArchived")}
            </p>
          ) : null}
          {children}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {row.is_archived ? (
          <Button
            variant="secondary"
            loading={restoring}
            onClick={onRestore}
            aria-label={t("list.restoreOne", { name })}
            data-testid="record-restore"
          >
            {restoring ? null : <ArchiveRestore aria-hidden="true" className="size-4" />}
            {t("list.restore")}
          </Button>
        ) : (
          <>
            <Button
              variant="secondary"
              onClick={onEdit}
              aria-label={t("list.editOne", { name })}
              data-testid="record-edit"
            >
              <Pencil aria-hidden="true" className="size-4" />
              {t("list.edit")}
            </Button>
            <Button
              variant="ghost"
              onClick={onArchive}
              aria-label={t("list.archiveOne", { name })}
              data-testid="record-archive"
            >
              <Archive aria-hidden="true" className="size-4" />
              {t("list.archive")}
            </Button>
          </>
        )}
      </div>
    </li>
  );
}
