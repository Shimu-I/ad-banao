import { ArrowRight, Check, Globe, Pencil, Share, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

const SIGN_UP = "/index.html#signup"; // the sign-up screen still lives on the old pages

function Section({ id, eyebrow, title, sub, children }: { id: string; eyebrow: string; title: string; sub?: string; children: ReactNode }) {
  return (
    <section id={id} className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <p className="font-sans text-xs font-semibold uppercase tracking-widest text-leaf">{eyebrow}</p>
      <h2 className="mt-2 max-w-2xl text-3xl font-semibold leading-tight sm:text-4xl">{title}</h2>
      {sub && <p className="mt-3 max-w-2xl text-lg text-fg-soft">{sub}</p>}
      <div className="mt-10">{children}</div>
    </section>
  );
}

function AdPreview() {
  const { t } = useTranslation();
  return (
    <div className="relative mx-auto w-full max-w-md rounded-3xl border border-line bg-panel p-5 shadow-card" aria-hidden>
      <div className="mb-4 flex items-center justify-between font-sans text-xs text-fg-soft">
        <span className="font-semibold text-fg">AdBanao</span>
        <span className="rounded-md bg-brand px-2.5 py-1 font-semibold text-brand-ink">{t("startFree")}</span>
      </div>
      <div className="rounded-2xl bg-sage p-6">
        <p className="text-3xl font-semibold leading-tight">Classic Panjabi</p>
        <p className="mt-1 text-fg-soft">Premium Cotton</p>
        <p className="mt-10 inline-block rounded-lg bg-brand px-4 py-2 text-2xl font-semibold text-brand-ink">৳1,299</p>
      </div>
      <p className="mt-4 flex items-center gap-2 rounded-lg bg-ok-bg px-3 py-2 font-sans text-sm font-medium text-ok-fg">
        <Check aria-hidden className="size-4" />
        {t("fb1.tag")}
      </p>
    </div>
  );
}

const FEATURES = [
  { n: 1, icon: ShieldCheck },
  { n: 2, icon: Pencil },
  { n: 3, icon: Share },
  { n: 4, icon: Globe },
] as const;

const EXAMPLES = ["fashion", "food", "beauty", "tech"] as const;
const FAQ = [1, 2, 3, 4] as const;
const STEPS = FAQ; // four steps and four questions

export function Home() {
  const { t } = useTranslation();

  return (
    <main id="top">
      <section className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:py-24">
        <div>
          <p className="flex items-center gap-3 font-sans text-xs font-semibold uppercase tracking-widest text-fg-soft">
            <span aria-hidden className="h-0.5 w-8 bg-brand" />
            {t("eyebrow.create")}
          </p>
          <h1 className="mt-5 text-5xl font-semibold leading-[1.05] sm:text-6xl">{t("h1")}</h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-fg-soft">{t("lede")}</p>
          <p className="mt-6 flex items-center gap-2 text-fg-soft">
            <ShieldCheck aria-hidden className="size-5 text-brand" />
            {t("note")}
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <a href={SIGN_UP} className={buttonVariants({ className: "px-6 py-3.5" })}>
              {t("trySample")}
              <ArrowRight aria-hidden className="size-4" />
            </a>
            <a href="#how" className={buttonVariants({ variant: "outline", className: "px-6 py-3.5" })}>
              {t("seeHow")}
            </a>
          </div>
        </div>
        <AdPreview />
      </section>

      <Section id="features" eyebrow={t("feat.eyebrow")} title={t("feat.title")} sub={t("feat.sub")}>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(({ n, icon: Icon }) => (
            <Card key={n}>
              <Icon aria-hidden className="size-6 text-leaf" />
              <h3 className="mt-4 text-xl font-semibold">{t(`fb${n}.t`)}</h3>
              <p className="mt-2 text-fg-soft">{t(`fb${n}.d`)}</p>
              <p className="mt-4 inline-block rounded-md bg-sage px-2.5 py-1 font-sans text-sm font-medium">{t(`fb${n}.tag`)}</p>
            </Card>
          ))}
        </div>
      </Section>

      <Section id="how" eyebrow={t("how.eyebrow")} title={t("how.title")} sub={t("how.sub")}>
        <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((n) => (
            <li key={n}>
              <Card className="h-full">
                <h3 className="text-xl font-semibold">{t(`s${n}.t`)}</h3>
                <p className="mt-2 text-fg-soft">{t(`s${n}.d`)}</p>
              </Card>
            </li>
          ))}
        </ol>
      </Section>

      <Section id="examples" eyebrow={t("ex.eyebrow")} title={t("ex.title")}>
        <div className="grid gap-5 sm:grid-cols-2">
          {EXAMPLES.map((key) => (
            <Card key={key}>
              <h3 className="text-xl font-semibold">{t(`ex.${key}`)}</h3>
              <p className="mt-2 text-fg-soft">{t(`ex.d.${key}`)}</p>
            </Card>
          ))}
        </div>
      </Section>

      <Section id="faq" eyebrow={t("faq.eyebrow")} title={t("faq.title")}>
        <div className="max-w-3xl divide-y divide-line rounded-2xl border border-line bg-panel">
          {FAQ.map((n) => (
            <details key={n} className="group px-5 py-4">
              <summary className="cursor-pointer list-none text-lg font-semibold marker:hidden">{t(`q${n}`)}</summary>
              <p className="mt-3 text-fg-soft">{t(`a${n}`)}</p>
            </details>
          ))}
        </div>
      </Section>

      <section className="mx-auto max-w-6xl px-4 pb-20 sm:px-6">
        <div className="rounded-3xl bg-sage px-6 py-12 text-center">
          <p className="font-sans text-xs font-semibold uppercase tracking-widest text-leaf">{t("cta.eyebrow")}</p>
          <h2 className="mx-auto mt-3 max-w-2xl text-3xl font-semibold sm:text-4xl">{t("cta.title")}</h2>
          <a href={SIGN_UP} className={buttonVariants({ className: "mt-8 px-6 py-3.5" })}>
            {t("cta.btn")}
            <ArrowRight aria-hidden className="size-4" />
          </a>
        </div>
      </section>
    </main>
  );
}
