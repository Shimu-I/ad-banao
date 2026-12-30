import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

/** The logo with the name of the app; it leads to the home page. */
export function BrandLink({ className }: { className?: string }) {
  const { t } = useTranslation();
  return (
    <a
      href="/"
      aria-label={t("auth.home")}
      className={cn("flex min-h-touch items-center gap-2 text-lead font-semibold", className)}
    >
      <span
        aria-hidden="true"
        className="flex size-8 items-center justify-center rounded-control bg-brand text-on-brand before:content-['a.']"
      />
      AdBanao
    </a>
  );
}
