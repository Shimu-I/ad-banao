import { useTranslation } from "react-i18next";

import { buttonStyles } from "@/shared/ui";

import { useFormat } from "../format";

/** Props of {@link Pager}. */
export interface PagerProps {
  data: { page: number; per_page: number; total: number };
  addressFor: (page: number) => string;
}

/** Says which rows are shown, and leads to the pages before and after. */
export function Pager({ data: { page, per_page, total }, addressFor }: PagerProps) {
  const { t } = useTranslation();
  const { count } = useFormat();
  const last = Math.min(total, page * per_page);
  const link = buttonStyles({ variant: "secondary" });
  return (
    <nav aria-label={t("admin.pages")} className="flex flex-wrap items-center justify-end gap-3">
      <p className="mr-auto text-fg-soft" data-testid="rows-shown">
        {t("admin.shown", { a: count((page - 1) * per_page + 1), b: count(last), t: count(total) })}
      </p>
      {page > 1 ? (
        <a href={addressFor(page - 1)} className={link} data-testid="page-before">
          {t("admin.previous")}
        </a>
      ) : null}
      {last < total ? (
        <a href={addressFor(page + 1)} className={link} data-testid="page-after">
          {t("admin.next")}
        </a>
      ) : null}
    </nav>
  );
}
