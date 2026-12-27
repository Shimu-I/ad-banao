import { ChevronDown } from "lucide-react";
import { useTranslation } from "react-i18next";

import page from "./page.module.css";
import { SectionHead } from "./SectionHead";

const QUESTIONS = [1, 2, 3, 4];

/** The questions people ask, each with its answer folded away. */
export function Questions() {
  const { t } = useTranslation();
  return (
    <section id="faq" className={page.section} aria-labelledby="faq-title">
      <SectionHead id="faq-title" eyebrow={t("faq.eyebrow")} title={t("faq.title")} />
      <div className="mx-auto max-w-3xl border-t border-line">
        {QUESTIONS.map((number) => (
          <details key={number} className="group border-b border-line">
            <summary className="flex min-h-touch cursor-pointer list-none items-center justify-between gap-4 py-4 text-lead font-semibold focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus [&::-webkit-details-marker]:hidden">
              {t(`q${String(number)}`)}
              <ChevronDown
                aria-hidden="true"
                className="size-5 shrink-0 text-outline group-open:rotate-180 motion-safe:transition-transform"
              />
            </summary>
            <p className="pb-4 text-fg-soft">{t(`a${String(number)}`)}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
