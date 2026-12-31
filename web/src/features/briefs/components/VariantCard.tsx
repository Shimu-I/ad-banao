import { useTranslation } from "react-i18next";

import { Button, buttonStyles } from "@/shared/ui";

import type { Variant } from "../variantsApi";

const REASONS = ["layout", "palette", "fonts", "background"] as const;

/** Props of {@link VariantCard}. */
export interface VariantCardProps {
  variant: Variant;
  /** The product, for the description of the picture. */
  name: string;
  /** This one is being made into an ad. */
  picking: boolean;
  /** One of the three is being made into an ad. */
  busy: boolean;
  onPick: () => void;
}

/** One suggested ad: its picture, why it looks as it does, and the button that makes an ad of it. */
export function VariantCard({ variant, name, picking, busy, onPick }: VariantCardProps) {
  const { t } = useTranslation();
  const { number, headline, reasons, background_source, image_url, ad_id } = variant;
  return (
    <li className="flex flex-col gap-3 rounded-card border border-line bg-surface p-4" data-testid="variant">
      <img
        src={image_url}
        alt={t("variants.picture", { number, name })}
        className="max-h-[70dvh] w-full rounded-control bg-sunken object-contain"
      />
      <h2 className="text-heading font-semibold wrap-anywhere" data-testid="variant-headline">
        {headline}
      </h2>
      <dl className="flex flex-col gap-2 text-body">
        {REASONS.map((name) => (
          <div key={name}>
            <dt className="text-caption font-semibold text-fg-soft">{t(`variants.why.${name}`)}</dt>
            <dd className="wrap-anywhere" data-testid="variant-reason">
              {reasons[name] ?? t(`variants.from.${background_source}`)}
            </dd>
          </div>
        ))}
      </dl>
      {ad_id === null ? (
        <Button
          className="mt-auto"
          variant="secondary"
          aria-label={t("variants.pickOne", { number })}
          loading={picking}
          disabled={busy && !picking}
          onClick={onPick}
          data-testid="variant-pick"
        >
          {t("variants.pick")}
        </Button>
      ) : (
        <a href={`/ads/${String(ad_id)}`} className={buttonStyles({ variant: "secondary", className: "mt-auto" })}>
          {t("variants.picked")}
        </a>
      )}
    </li>
  );
}
