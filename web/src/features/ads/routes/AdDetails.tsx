import { useParams } from "@tanstack/react-router";
import { ArrowLeft, Pencil } from "lucide-react";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { useBrands } from "@/features/brands";
import { useProducts } from "@/features/products";
import { ApiError } from "@/shared/api/client";
import { usePageTitle } from "@/shared/lib/usePageTitle";
import { buttonStyles, EmptyState, ErrorState, Skeleton, SkeletonGroup } from "@/shared/ui";

import { type Ad, pictureUrl, useAd, useCheck } from "../api";
import { ExportButtons } from "../components/ExportButtons";
import { History } from "../components/History";
import { PostText } from "../components/PostText";
import { Scorecard } from "../components/Scorecard";
import { StatusChip } from "../components/StatusChip";
import { postOf } from "../post";
import type { PlatformId } from "../postText";

/** The page of one ad at /next/ads/7: its picture, checks and history, and the way to approve, download and share it. */
export function AdDetails() {
  const { t } = useTranslation();
  const id = Number(useParams({ strict: false, select: (params) => (params as { adId?: string }).adId }));
  const real = Number.isSafeInteger(id) && id > 0;
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-6" data-testid="ad-page">
      <a
        href="/next/dashboard"
        className="flex min-h-touch items-center gap-2 self-start font-medium text-outline hover:underline"
        data-testid="back-to-ads"
      >
        <ArrowLeft aria-hidden="true" className="size-5" />
        {t("ads.back")}
      </a>
      {real ? <Loaded key={id} id={id} /> : <Missing />}
    </main>
  );
}

function Missing() {
  const { t } = useTranslation();
  return <EmptyState title={t("ads.missing")} description={t("ads.missingText")} />;
}

function Loaded({ id }: { id: number }) {
  const { data: ad, error, isFetching, refetch } = useAd(id);
  if (ad) return <Details ad={ad} />;
  if (error instanceof ApiError && error.status === 404) return <Missing />;
  if (error) return <ErrorState error={error} onRetry={() => void refetch()} retrying={isFetching} />;
  return (
    <SkeletonGroup className="sk-grid grid lg:grid-cols-2">
      <Skeleton className="aspect-square h-auto rounded-card" />
      <Skeleton className="h-60 rounded-card" />
    </SkeletonGroup>
  );
}

function Details({ ad }: { ad: Ad }) {
  const { t } = useTranslation();
  const heading = useRef<HTMLHeadingElement>(null);
  const check = useCheck(ad.id);
  const products = useProducts();
  const brands = useBrands();
  const [platform, setPlatform] = useState<PlatformId>("facebook");
  usePageTitle(`AdBanao – ${ad.product_name}`);

  const product = products.data?.find(({ id }) => id === ad.product_id);
  const brand = brands.data?.find(({ id }) => id === product?.brand_id);
  // Without the product's facts there is no text; the picture can still be shared.
  const text = product ? postOf(ad, product, brand?.name ?? "", platform) : "";
  const pending = products.isPending || brands.isPending;

  return (
    <>
      <div className="flex flex-col items-start gap-6 lg:flex-row">
        <img
          src={pictureUrl(ad)}
          alt={t("ads.picture", { name: ad.product_name })}
          className="max-h-[80dvh] w-full rounded-card border border-line bg-sunken object-contain lg:sticky lg:top-20 lg:w-1/2"
          data-testid="ad-picture"
        />
        <div className="flex w-full min-w-0 flex-col gap-6 lg:flex-1">
          <div className="flex flex-col gap-2">
            <StatusChip status={ad.status} />
            <h1
              ref={heading}
              tabIndex={-1}
              className="text-title font-semibold wrap-anywhere outline-none"
              data-testid="ad-name"
            >
              {ad.product_name}
            </h1>
            <p className="text-lead wrap-anywhere text-fg-soft">{ad.headline}</p>
          </div>
          <ExportButtons ad={ad} check={check} text={pending ? null : text} heading={heading} />
          <a
            href={`/next/create?ad=${String(ad.id)}`}
            className={buttonStyles({ variant: "ghost", className: "self-start" })}
            data-testid="edit-ad"
          >
            <Pencil aria-hidden="true" className="size-4" />
            {t("ads.edit")}
          </a>
          <Scorecard check={check} />
          {text ? <PostText platform={platform} onPlatform={setPlatform} text={text} /> : null}
        </div>
      </div>
      <History adId={ad.id} />
    </>
  );
}
