import { ArrowDown, ArrowUp } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";
import { buttonStyles, EmptyState, Input, Select } from "@/shared/ui";

import {
  addressOf,
  LANGUAGES,
  ROLES,
  SORTS,
  STATUSES,
  useAddressQuery,
  type UserFilters,
  userFiltersOf,
  useOpen,
} from "../address";
import { exportUsers, type UserRow, useUsers } from "../api";
import { AccountBadges, AccountStatus } from "../components/Badge";
import { AdminPage } from "../components/AdminPage";
import { ExportButton } from "../components/ExportButton";
import { Loaded } from "../components/Loaded";
import { Pager } from "../components/Pager";
import { useFormat } from "../format";

/** Typing pauses this long before the list is asked for again. */
const TYPING_MS = 300;

const COLUMNS: Record<(typeof SORTS)[number], string> = {
  name: "admin.name",
  joined: "admin.joined",
  last_active: "admin.lastActive",
  sign_ins: "admin.signIns",
  products: "admin.products",
  ads: "admin.adCount",
};
/** On a phone the name, the address and the status are enough; the rest is on the user's page. */
const WIDE = "hidden md:table-cell";

/** The user list at /next/admin/users: search, filter, sort, open a user, download the list. */
export function UsersPage() {
  const { t } = useTranslation();
  const filters = userFiltersOf(useAddressQuery());
  const users = useUsers(filters);
  return (
    <AdminPage
      title={t("admin.users")}
      actions={
        <ExportButton
          label={t("admin.exportUsers")}
          load={() => exportUsers(filters)}
          fileName="adbanao-users.csv"
          data-testid="export-users"
        />
      }
    >
      <Filters filters={filters} />
      <Loaded query={users}>
        {(data) =>
          data.items.length ? (
            <>
              <UserTable users={data.items} filters={filters} />
              <Pager data={data} addressFor={(page) => addressOf("users", { ...filters, page })} />
            </>
          ) : (
            <EmptyState
              title={t("admin.noUsers")}
              description={t("admin.noUsersText")}
              action={
                <a href={addressOf("users")} className={buttonStyles({ variant: "secondary" })}>
                  {t("admin.showAll")}
                </a>
              }
            />
          )
        }
      </Loaded>
    </AdminPage>
  );
}

function Filters({ filters }: { filters: UserFilters }) {
  const { t } = useTranslation();
  const open = useOpen();
  const choices = [
    ["status", STATUSES, (value: string) => t(`admin.status.${value}`)],
    ["role", ROLES, (value: string) => t(`admin.role.${value}`)],
    [
      "language",
      LANGUAGES,
      (value: string) => (value === "all" ? t("admin.language.all") : value === "bn" ? "বাংলা" : "English"),
    ],
  ] as const;
  return (
    <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-[2fr_1fr_1fr_1fr]">
      <div className="sm:col-span-3 lg:col-span-1">
        <Search filters={filters} />
      </div>
      {choices.map(([name, values, label]) => (
        <Select
          key={name}
          label={t(`admin.${name}`)}
          value={filters[name]}
          data-testid={`filter-${name}`}
          onChange={(event) => {
            open(addressOf("users", { ...filters, [name]: event.target.value, page: 1 }));
          }}
        >
          {values.map((value) => (
            <option key={value} value={value}>
              {label(value)}
            </option>
          ))}
        </Select>
      ))}
    </div>
  );
}

function Search({ filters }: { filters: UserFilters }) {
  const { t } = useTranslation();
  const open = useOpen();
  const [text, setText] = useState(filters.q);
  const [seen, setSeen] = useState(filters.q);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  // Back, or "Show everyone", changed the address: the box follows. While typing, the address follows the box.
  if (seen !== filters.q) {
    setSeen(filters.q);
    if (filters.q !== text.trim()) setText(filters.q);
  }
  useEffect(
    () => () => {
      clearTimeout(timer.current);
    },
    [],
  );
  return (
    <Input
      type="search"
      label={t("admin.search")}
      value={text}
      maxLength={100}
      data-testid="user-search"
      onChange={(event) => {
        const typed = event.target.value;
        setText(typed);
        clearTimeout(timer.current);
        timer.current = setTimeout(() => {
          open(addressOf("users", { ...filters, q: typed.trim(), page: 1 }), { replace: true });
        }, TYPING_MS);
      }}
    />
  );
}

function UserTable({ users, filters }: { users: UserRow[]; filters: UserFilters }) {
  const { t } = useTranslation();
  const { count, date, ago } = useFormat();
  return (
    <table className="w-full border-collapse text-left">
      <thead>
        <tr className="border-b border-control">
          {SORTS.map((sort) => (
            <SortHeader key={sort} sort={sort} filters={filters} />
          ))}
          <th scope="col" className="p-2 text-caption text-fg-soft">
            {t("admin.status")}
          </th>
        </tr>
      </thead>
      <tbody>
        {users.map((user) => (
          <tr
            key={user.id}
            data-testid="user-row"
            data-email={user.email}
            className="relative border-b border-line hover:bg-sunken"
          >
            <td className="p-2">
              <span className="flex flex-wrap items-center gap-2">
                {/* The link covers the whole row. */}
                <a
                  href={addressOf(`users/${String(user.id)}`, filters)}
                  className="font-medium wrap-anywhere text-outline after:absolute after:inset-0 hover:underline"
                >
                  {user.display_name}
                </a>
                <AccountBadges user={user} />
              </span>
              <span className="text-caption wrap-anywhere text-fg-soft">{user.email}</span>
            </td>
            <td className={cn(WIDE, "p-2 whitespace-nowrap")}>{date(user.created_at)}</td>
            <td className={cn(WIDE, "p-2 whitespace-nowrap")}>{ago(user.last_active)}</td>
            {[user.sign_ins, user.products, user.ads].map((value, index) => (
              <td key={SORTS[index + 3]} className={cn(WIDE, "p-2 tabular-nums")}>
                {count(value)}
              </td>
            ))}
            <td className="p-2">
              <AccountStatus active={user.is_active} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function SortHeader({ sort, filters }: { sort: (typeof SORTS)[number]; filters: UserFilters }) {
  const { t } = useTranslation();
  const chosen = filters.sort === sort;
  const up = filters.direction === "asc";
  // A second click turns the order round; a new column starts with the most, or with A.
  const direction = chosen ? (up ? "desc" : "asc") : sort === "name" ? "asc" : "desc";
  const Arrow = up ? ArrowUp : ArrowDown;
  return (
    <th
      scope="col"
      aria-sort={chosen ? (up ? "ascending" : "descending") : undefined}
      className={cn("p-2 text-caption", sort !== "name" && WIDE)}
    >
      <a
        href={addressOf("users", { ...filters, sort, direction, page: 1 })}
        className="inline-flex min-h-touch items-center gap-1 text-fg-soft hover:underline"
      >
        {t(COLUMNS[sort])}
        {chosen ? <Arrow aria-hidden="true" className="size-4" /> : null}
      </a>
    </th>
  );
}
