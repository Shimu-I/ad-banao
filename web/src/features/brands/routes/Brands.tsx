import { useTranslation } from "react-i18next";

import { CollectionPage } from "@/shared/ui";

import { type Brand, logoUrl, useArchiveBrand, useBrands, useRestoreBrand } from "../api";
import { BrandSheet } from "../components/BrandSheet";

/** The brands page at /next/brands. */
export function Brands() {
  const { t } = useTranslation();
  const brands = useBrands();
  const archive = useArchiveBrand();
  const restore = useRestoreBrand();
  return (
    <CollectionPage
      title={t("brands.title")}
      lede={t("brands.lede")}
      rows={brands}
      addLabel={t("brands.add")}
      empty={{ title: t("brands.none"), description: t("brands.noneText") }}
      picture={logoUrl}
      details={(brand) => <Swatches brand={brand} />}
      form={(brand, close) => <BrandSheet brand={brand} onClose={close} />}
      archive={archive}
      restore={restore}
      restoreRefused={() => t("brands.restoreTaken")}
    />
  );
}

/** The colours of a brand; its form names them. */
function Swatches({ brand }: { brand: Brand }) {
  const colors = [...new Set([...brand.primary_colors, ...brand.secondary_colors])];
  return (
    <div aria-hidden="true" className="flex flex-wrap gap-1">
      {colors.map((color) => (
        <span key={color} className="size-5 rounded-full border border-control" style={{ background: color }} />
      ))}
    </div>
  );
}
