import { useState } from "react";
import { useTranslation } from "react-i18next";

import { photoUrl, useProducts } from "@/features/products";
import { buttonStyles, CollectionPage, Tabs } from "@/shared/ui";

import {
  type Audience,
  type Brief,
  useArchiveAudience,
  useArchiveBrief,
  useAudiences,
  useBriefs,
  useRestoreAudience,
  useRestoreBrief,
} from "../api";
import { AudienceSheet } from "../components/AudienceSheet";
import { BriefSheet } from "../components/BriefSheet";
import { LANGUAGES } from "../schemas";

/** The page at /briefs: what the ads should do, and the audiences they can be for. */
export function Briefs() {
  const { t } = useTranslation();
  const [tab, setTab] = useState<"briefs" | "audiences">("briefs");
  return (
    <div className="mx-auto w-full max-w-6xl pt-4">
      <Tabs
        label={t("briefs.title")}
        value={tab}
        onChange={setTab}
        tabs={[
          { id: "briefs", label: t("briefs.title"), content: <BriefList /> },
          { id: "audiences", label: t("audiences.title"), content: <AudienceList /> },
        ]}
      />
    </div>
  );
}

function BriefList() {
  const { t } = useTranslation();
  const briefs = useBriefs();
  const products = useProducts();
  const audiences = useAudiences();
  const archive = useArchiveBrief();
  const restore = useRestoreBrief();

  const productOf = ({ product_id }: Brief) => products.data?.find(({ id }) => id === product_id);
  const buyersOf = ({ segment, audience_id }: Brief) =>
    segment ? t(`briefs.segment.${segment}`) : audiences.data?.find(({ id }) => id === audience_id)?.name;
  const noProduct = products.data?.every((product) => product.is_archived);

  // A brief is shown with its product and buyers, so the page waits for all three lists.
  const lists = [briefs, products, audiences];
  const rows = {
    data: products.data && audiences.data && briefs.data,
    error: briefs.error ?? products.error ?? audiences.error,
    isFetching: lists.some((list) => list.isFetching),
    refetch: () => Promise.all(lists.map((list) => list.refetch())),
  };

  return (
    <CollectionPage
      title={t("briefs.title")}
      lede={t("briefs.lede")}
      rows={rows}
      addLabel={t("briefs.add")}
      empty={{ title: t("briefs.none"), description: t(noProduct ? "briefs.needsProduct" : "briefs.noneText") }}
      instead={
        noProduct ? (
          <a href="/products" className={buttonStyles()}>
            {t("products.add")}
          </a>
        ) : undefined
      }
      picture={(brief) => {
        const product = productOf(brief);
        return product ? photoUrl(product) : null;
      }}
      details={(brief) => (
        <>
          <p>{t(`briefs.goal.${brief.goal}`)}</p>
          <p className="text-caption text-fg-soft">
            {[
              buyersOf(brief),
              brief.occasion && t(`briefs.occasion.${brief.occasion}`),
              LANGUAGES[brief.language],
              t(`editor.format.${brief.size}`),
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {brief.offer_text ? <p className="break-words">{brief.offer_text}</p> : null}
          {brief.is_archived ? null : (
            <a
              href={`/briefs/${String(brief.id)}`}
              className={buttonStyles({ variant: "secondary", className: "self-start" })}
              aria-label={t("briefs.adsFor", { name: brief.name })}
              data-testid="brief-ads"
            >
              {t("briefs.ads")}
            </a>
          )}
        </>
      )}
      form={(brief, close) => (
        <BriefSheet brief={brief} products={products.data ?? []} audiences={audiences.data ?? []} onClose={close} />
      )}
      archive={archive}
      restore={restore}
      restoreRefused={() => t("briefs.restoreProduct")}
    />
  );
}

function AudienceList() {
  const { t } = useTranslation();
  const audiences = useAudiences();
  const archive = useArchiveAudience();
  const restore = useRestoreAudience();
  return (
    <CollectionPage
      title={t("audiences.title")}
      lede={t("audiences.lede")}
      rows={audiences}
      addLabel={t("audiences.add")}
      empty={{ title: t("audiences.none"), description: t("audiences.noneText") }}
      details={(audience: Audience) => (
        <>
          <p>
            {t("audiences.ages", { min: audience.age_min, max: audience.age_max })}
            {" · "}
            {t(`audiences.gender.${audience.gender_focus}`)}
          </p>
          <p className="text-caption text-fg-soft">
            {[
              t(audience.location_type ? `audiences.place.${audience.location_type}` : "audiences.anyPlace"),
              LANGUAGES[audience.language],
              ...audience.interests,
            ].join(" · ")}
          </p>
        </>
      )}
      form={(audience, close) => <AudienceSheet audience={audience} onClose={close} />}
      archive={archive}
      restore={restore}
      restoreRefused={() => t("audiences.restoreTaken")}
    />
  );
}
