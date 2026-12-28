import { useLocation } from "@tanstack/react-router";
import { Plus } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useProducts } from "@/features/products";
import { formatDate } from "@/shared/lib/dates";
import { go } from "@/shared/lib/nav";
import { usePageTitle } from "@/shared/lib/usePageTitle";
import { cn } from "@/shared/lib/utils";
import { Button, buttonStyles, EmptyState, ErrorState, Select, Skeleton, SkeletonGroup } from "@/shared/ui";

import { type Ad, type AdFilters, pictureUrl, useGallery } from "../api";
import { isState, STATES, StatusChip } from "../components/StatusChip";

/** The address of the gallery with these filters: they are part of it, so Back and a bookmark keep them. */
function addressOf({ status, product_id }: AdFilters): string {
  const query = new URLSearchParams();
  if (status) query.set("status", status);
  if (product_id) query.set("product", String(product_id));
  return `/next/dashboard${query.size ? `?${query.toString()}` : ""}`;
}

/** The filters in the address; what makes no sense there is left out. */
function filtersOf(search: Readonly<Record<string, unknown>>): AdFilters {
  const product = Number(search.product);
  return {
    ...(isState(search.status) ? { status: search.status } : {}),
    ...(Number.isSafeInteger(product) && product > 0 ? { product_id: product } : {}),
  };
}

/** The dashboard at /next/dashboard: every saved ad with its status, newest first. */
export function Gallery() {
  const { t } = useTranslation();
  const filters = filtersOf(useLocation({ select: ({ search }) => search as Record<string, unknown> }));
  const gallery = useGallery(filters);
  const ads = gallery.data?.pages.flatMap(({ items }) => items);
  const filtered = filters.status !== undefined || filters.product_id !== undefined;
  usePageTitle(`AdBanao – ${t("ads.title")}`);

  const add = (
    <a href="/next/create" className={buttonStyles()} data-testid="new-ad">
      <Plus aria-hidden="true" className="size-5" />
      {t("ads.new")}
    </a>
  );

  let list: ReactNode;
  if (!ads)
    list = gallery.error ? (
      <ErrorState error={gallery.error} onRetry={() => void gallery.refetch()} retrying={gallery.isFetching} />
    ) : (
      <SkeletonGroup className="sk-grid grid grid-cols-2 lg:grid-cols-4">
        {["one", "two", "three", "four"].map((key) => (
          <Skeleton key={key} className="h-64 rounded-card" />
        ))}
      </SkeletonGroup>
    );
  else if (ads.length === 0)
    list = filtered ? (
      <EmptyState
        title={t("ads.noMatch")}
        description={t("ads.noMatchText")}
        action={
          <a href={addressOf({})} className={buttonStyles({ variant: "secondary" })}>
            {t("ads.showAll")}
          </a>
        }
      />
    ) : (
      <EmptyState title={t("ads.none")} description={t("ads.noneText")} action={add} />
    );
  else
    list = (
      <ul className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {ads.map((ad) => (
          <Card key={ad.id} ad={ad} />
        ))}
      </ul>
    );

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8" data-testid="dashboard">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-title font-semibold">{t("ads.title")}</h1>
          <p className="text-fg-soft">{t("ads.lede")}</p>
        </div>
        {ads?.length || filtered ? add : null}
      </div>
      {ads?.length || filtered ? <Filters {...filters} /> : null}
      {list}
      {gallery.hasNextPage ? (
        <Button
          variant="secondary"
          className="self-center"
          loading={gallery.isFetchingNextPage}
          onClick={() => void gallery.fetchNextPage()}
          data-testid="more-ads"
        >
          {t("ads.more")}
        </Button>
      ) : null}
    </main>
  );
}

function Filters(filters: AdFilters) {
  const { t } = useTranslation();
  const products = useProducts();
  const choices = [
    { status: undefined, label: "ads.all" },
    ...Object.entries(STATES).flatMap(([status, { label }]) => (isState(status) ? [{ status, label }] : [])),
  ];
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <nav aria-label={t("ads.byStatus")} className="flex flex-wrap gap-2">
        {choices.map(({ status, label }) => {
          const chosen = filters.status === status;
          return (
            <a
              key={label}
              href={addressOf({ ...filters, status })}
              aria-current={chosen ? "true" : undefined}
              data-testid={`filter-${status ?? "all"}`}
              className={cn(
                "flex min-h-touch items-center rounded-control border border-control px-3 font-medium hover:bg-sunken",
                "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus",
                chosen && "border-transparent bg-brand text-on-brand hover:bg-brand-strong",
              )}
            >
              {t(label)}
            </a>
          );
        })}
      </nav>
      {(products.data?.length ?? 0) > 1 || filters.product_id ? (
        <div className="w-full sm:w-64">
          <Select
            label={t("ads.byProduct")}
            value={filters.product_id ?? ""}
            onChange={(event) => {
              go(addressOf({ ...filters, product_id: Number(event.target.value) || undefined }));
            }}
            data-testid="filter-product"
          >
            <option value="">{t("ads.allProducts")}</option>
            {products.data?.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </Select>
        </div>
      ) : null}
    </div>
  );
}

function Card({ ad }: { ad: Ad }) {
  const { i18n } = useTranslation();
  return (
    <li className="flex">
      <a
        href={`/next/ads/${String(ad.id)}`}
        data-testid="ad-card"
        className="flex w-full min-w-0 flex-col gap-2 rounded-card border border-line bg-surface p-3 hover:border-control focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus"
      >
        <img
          src={pictureUrl(ad)}
          alt=""
          loading="lazy"
          className="aspect-square w-full rounded-control bg-sunken object-contain"
        />
        <StatusChip status={ad.status} />
        <h2 className="font-semibold wrap-anywhere">{ad.product_name}</h2>
        <p className="line-clamp-2 text-caption wrap-anywhere text-fg-soft">{ad.headline}</p>
        <p className="mt-auto text-caption text-fg-soft">{formatDate(ad.created_at, i18n.language)}</p>
      </a>
    </li>
  );
}
