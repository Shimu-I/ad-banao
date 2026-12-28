import { useTranslation } from "react-i18next";

import { useBrands } from "@/features/brands";
import { formatPrice } from "@/shared/lib/money";
import { buttonStyles, CollectionPage } from "@/shared/ui";

import { photoUrl, type Product, useArchiveProduct, useProducts, useRestoreProduct } from "../api";
import { ProductSheet } from "../components/ProductSheet";

/** The products page at /next/products. */
export function Products() {
  const { t, i18n } = useTranslation();
  const products = useProducts();
  const brands = useBrands();
  const archive = useArchiveProduct();
  const restore = useRestoreProduct();

  const active = brands.data?.filter((brand) => !brand.is_archived);
  const brandOf = ({ brand_id }: Product) => brands.data?.find(({ id }) => id === brand_id);
  const priceOf = ({ price, currency, unit }: Product) =>
    [price === null ? t("products.noPrice") : formatPrice(price, currency, i18n.language), unit]
      .filter(Boolean)
      .join(" · ");
  const noBrand = active?.length === 0;

  // A product is shown with its brand, so the page waits for both lists.
  const rows = {
    data: brands.data && products.data,
    error: products.error ?? brands.error,
    isFetching: products.isFetching || brands.isFetching,
    refetch: () => Promise.all([products.refetch(), brands.refetch()]),
  };

  return (
    <CollectionPage
      title={t("products.title")}
      lede={t("products.lede")}
      rows={rows}
      addLabel={t("products.add")}
      empty={{ title: t("products.none"), description: t(noBrand ? "products.needsBrand" : "products.noneText") }}
      instead={
        noBrand ? (
          <a href="/next/brands" className={buttonStyles()}>
            {t("brands.add")}
          </a>
        ) : undefined
      }
      picture={photoUrl}
      details={(product) => (
        <>
          <p className="text-caption text-fg-soft">{brandOf(product)?.name}</p>
          <p>{priceOf(product)}</p>
        </>
      )}
      form={(product, close) => <ProductSheet product={product} brands={active ?? []} onClose={close} />}
      archive={archive}
      restore={restore}
      restoreRefused={(product) => t(brandOf(product)?.is_archived ? "products.restoreBrand" : "products.restoreTaken")}
    />
  );
}
