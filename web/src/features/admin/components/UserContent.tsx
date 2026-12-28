import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { StatusChip } from "@/features/ads";

import { adPictureUrl, type UserContent as Content, useUserContent } from "../api";
import { useFormat } from "../format";
import { Badge } from "./Badge";
import { Card } from "./Card";
import { Loaded } from "./Loaded";

/** What a user has made: every ad with its picture, then products and brands. */
export function UserContent({ userId }: { userId: number }) {
  const { t } = useTranslation();
  const { count, date } = useFormat();
  const content = useUserContent(userId);
  return (
    <Card title={t("admin.user.made")} data-testid="user-content">
      <Loaded query={content}>
        {({ ads, products, brands, ad_total, product_total, brand_total }) => (
          <>
            <Part title={t("admin.user.ads", { n: count(ad_total) })} shown={ads.length} total={ad_total}>
              <ul className="grid grid-cols-2 gap-4 lg:grid-cols-4" data-testid="user-ads">
                {ads.map((ad) => (
                  <AdCard key={ad.id} ad={ad} />
                ))}
              </ul>
            </Part>
            <div className="grid gap-6 lg:grid-cols-2">
              <Part
                title={t("admin.user.products", { n: count(product_total) })}
                shown={products.length}
                total={product_total}
              >
                <ul data-testid="user-products">
                  {products.map((product) => (
                    <Line key={product.id} name={product.name} date={date(product.created_at)}>
                      {product.brand_name}
                      {product.is_archived ? ` · ${t("admin.user.archived")}` : ""}
                      {product.has_photo ? "" : ` · ${t("admin.user.noPhoto")}`}
                    </Line>
                  ))}
                </ul>
              </Part>
              <Part title={t("admin.user.brands", { n: count(brand_total) })} shown={brands.length} total={brand_total}>
                <ul data-testid="user-brands">
                  {brands.map((brand) => (
                    <Line key={brand.id} name={brand.name} date={date(brand.created_at)}>
                      {[brand.is_archived && t("admin.user.archived"), !brand.has_logo && t("admin.user.noLogo")]
                        .filter(Boolean)
                        .join(" · ")}
                    </Line>
                  ))}
                </ul>
              </Part>
            </div>
          </>
        )}
      </Loaded>
    </Card>
  );
}

function Part({ title, shown, total, children }: { title: string; shown: number; total: number; children: ReactNode }) {
  const { t } = useTranslation();
  const { count } = useFormat();
  return (
    <div className="flex flex-col gap-3">
      <h3 className="font-semibold">{title}</h3>
      {shown ? children : <p className="text-fg-soft">{t("admin.user.nothing")}</p>}
      {total > shown ? (
        <p className="text-caption text-fg-soft">{t("admin.user.newest", { n: count(shown), total: count(total) })}</p>
      ) : null}
    </div>
  );
}

function Line({ name, date, children }: { name: string; date: string; children: ReactNode }) {
  return (
    <li className="flex justify-between gap-4 border-b border-line py-2">
      <span className="flex min-w-0 flex-col wrap-anywhere">
        <span className="font-medium">{name}</span>
        <span className="text-caption text-fg-soft">{children}</span>
      </span>
      <span className="shrink-0 text-caption text-fg-soft">{date}</span>
    </li>
  );
}

function AdCard({ ad }: { ad: Content["ads"][number] }) {
  const { t } = useTranslation();
  const { date } = useFormat();
  const picture = adPictureUrl(ad.id);
  return (
    <li className="flex min-w-0 flex-col items-start gap-2 rounded-card border border-line p-3">
      {ad.has_picture ? (
        <a href={picture} target="_blank" rel="noopener" className="w-full">
          <img
            src={picture}
            alt={t("admin.user.picture", { n: ad.headline ?? ad.product_name })}
            loading="lazy"
            className="aspect-square w-full rounded-control bg-sunken object-contain"
          />
        </a>
      ) : (
        <span className="flex aspect-square w-full items-center justify-center rounded-control bg-sunken text-fg-soft">
          {t("admin.user.noPicture")}
        </span>
      )}
      <span className="flex flex-wrap gap-1">
        <StatusChip status={ad.status} />
        <Badge>{ad.language.toUpperCase()}</Badge>
      </span>
      <strong className="wrap-anywhere">{ad.headline ?? ad.product_name}</strong>
      <span className="text-caption wrap-anywhere text-fg-soft">{ad.product_name}</span>
      <span className="text-caption text-fg-soft">{t("admin.user.madeOn", { d: date(ad.created_at) })}</span>
    </li>
  );
}
