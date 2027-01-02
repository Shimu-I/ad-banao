import { useParams } from "@tanstack/react-router";
import { ArrowLeft, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";

import { ApiError } from "@/shared/api/client";
import { formatDate } from "@/shared/lib/dates";
import { go } from "@/shared/lib/nav";
import { useErrorText } from "@/shared/lib/useErrorText";
import { usePageTitle } from "@/shared/lib/usePageTitle";
import { Button, EmptyState, ErrorState, Notice, Skeleton, SkeletonGroup } from "@/shared/ui";

import { VariantCard } from "../components/VariantCard";
import { type Design, useBrief, useMakeVariants, usePickVariant, useVariants } from "../variantsApi";

/** The page at /briefs/3: asks for three ads for a brief, shows why each looks as it does, and makes an ad of one. */
export function Variants() {
  const { t } = useTranslation();
  const id = Number(useParams({ strict: false, select: (params) => (params as { briefId?: string }).briefId }));
  const real = Number.isSafeInteger(id) && id > 0;
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-6">
      <a
        href="/briefs"
        className="flex min-h-touch items-center gap-2 self-start font-medium text-outline hover:underline"
      >
        <ArrowLeft aria-hidden="true" className="size-5" />
        {t("variants.back")}
      </a>
      {real ? <Loaded key={id} id={id} /> : <Missing />}
    </main>
  );
}

function Missing() {
  const { t } = useTranslation();
  return <EmptyState title={t("variants.missing")} description={t("variants.missingText")} />;
}

function Loaded({ id }: { id: number }) {
  const brief = useBrief(id);
  const variants = useVariants(id);
  const error = brief.error ?? variants.error;
  if (brief.data && variants.data !== undefined)
    return <Suggestions id={id} name={brief.data.product_name} design={variants.data} />;
  if (error instanceof ApiError && error.status === 404) return <Missing />;
  if (error)
    return (
      <ErrorState
        error={error}
        onRetry={() => void Promise.all([brief.refetch(), variants.refetch()])}
        retrying={brief.isFetching || variants.isFetching}
      />
    );
  return (
    <SkeletonGroup>
      <Skeleton className="h-8 w-1/2" />
      <Skeleton className="h-60 rounded-card" />
    </SkeletonGroup>
  );
}

function Suggestions({ id, name, design }: { id: number; name: string; design: Design | null }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const make = useMakeVariants(id);
  const pick = usePickVariant(id);
  usePageTitle(`AdBanao – ${name}`);
  return (
    <>
      <div className="flex flex-col gap-2">
        <h1 className="text-title font-semibold wrap-anywhere">{t("variants.title", { name })}</h1>
        <p className="text-lead text-fg-soft">{t("variants.lede")}</p>
      </div>
      <Button
        className="self-start"
        loading={make.isPending}
        onClick={() => {
          pick.reset();
          make.mutate();
        }}
        data-testid="make-variants"
      >
        {make.isPending ? null : <Sparkles aria-hidden="true" className="size-5" />}
        {t(design ? "variants.again" : "variants.make")}
      </Button>
      {make.isPending ? <Notice tone="info">{t("variants.working")}</Notice> : null}
      <Notice tone="error">{errorText(make.error ?? pick.error)}</Notice>
      {design ? (
        <Three name={name} design={design} pick={pick} />
      ) : (
        <p className="text-fg-soft">{t("variants.none")}</p>
      )}
    </>
  );
}

type Pick = ReturnType<typeof usePickVariant>;

function Three({ name, design, pick }: { name: string; design: Design; pick: Pick }) {
  const { t, i18n } = useTranslation();
  const { strategy, source, expires_at, variants } = design;
  return (
    <section className="flex flex-col gap-4" aria-label={t("variants.three")}>
      <div className="flex flex-col gap-1">
        <h2 className="text-heading font-semibold wrap-anywhere">{strategy.angle}</h2>
        <p className="wrap-anywhere">{strategy.message}</p>
        {source === "basic" ? <p className="text-fg-soft">{t("variants.basic")}</p> : null}
        <p className="text-caption text-fg-soft">
          {t("variants.kept", { until: formatDate(expires_at, i18n.language, true) })}
        </p>
      </div>
      <ul className="grid gap-4 lg:grid-cols-3">
        {variants.map((variant) => (
          <VariantCard
            key={variant.number}
            variant={variant}
            name={name}
            picking={pick.isPending && pick.variables.number === variant.number}
            busy={pick.isPending}
            onPick={() => {
              pick.mutate(
                { design_id: design.id, number: variant.number },
                {
                  onSuccess: (ad) => {
                    go(`/ads/${String(ad.id)}`);
                  },
                },
              );
            }}
          />
        ))}
      </ul>
    </section>
  );
}
