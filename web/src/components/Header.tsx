import { Menu, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { LangToggle } from "@/components/LangToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button, buttonVariants } from "@/components/ui/button";

// The sign-in and sign-up screens still live on the old pages. They move to this app in a later step.
const SIGN_IN = "/index.html#signin";
const SIGN_UP = "/index.html#signup";

const LINKS = [
  { href: "#how", key: "nav.how" },
  { href: "#features", key: "nav.features" },
  { href: "#examples", key: "nav.examples" },
  { href: "#faq", key: "nav.faq" },
] as const;

export function Header() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 bg-bg">
      <div className="mx-auto flex max-w-6xl items-center gap-4 border-b border-line px-4 py-4 sm:px-6">
        <a href="#top" className="flex items-center gap-2.5 font-sans text-xl font-semibold text-fg">
          <span className="grid size-9 place-items-center rounded-lg bg-brand pb-0.5 text-xl font-bold text-white">
            a.
          </span>
          AdBanao
        </a>

        <nav aria-label="Main" className="mx-auto hidden gap-8 font-sans text-sm font-medium text-fg-soft md:flex">
          {LINKS.map((link) => (
            <a key={link.href} href={link.href} className="hover:text-fg">
              {t(link.key)}
            </a>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-2 md:ml-0">
          <LangToggle />
          <ThemeToggle />
          <a href={SIGN_IN} className="hidden px-2 font-sans text-sm font-medium text-fg sm:inline">
            {t("signin")}
          </a>
          <a href={SIGN_UP} className={buttonVariants({ size: "sm", className: "hidden font-sans sm:inline-flex" })}>
            {t("getStarted")}
          </a>
          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            aria-label={t("aria.menu")}
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X aria-hidden className="size-5" /> : <Menu aria-hidden className="size-5" />}
          </Button>
        </div>
      </div>

      {open && (
        <nav aria-label="Mobile" className="border-b border-line bg-bg px-4 pb-4 font-sans md:hidden">
          <ul className="grid gap-1">
            {LINKS.map((link) => (
              <li key={link.href}>
                <a href={link.href} className="block rounded-lg px-3 py-2 hover:bg-fg/5" onClick={() => setOpen(false)}>
                  {t(link.key)}
                </a>
              </li>
            ))}
            <li>
              <a href={SIGN_IN} className="block rounded-lg px-3 py-2 hover:bg-fg/5">
                {t("signin")}
              </a>
            </li>
            <li>
              <a href={SIGN_UP} className="block rounded-lg px-3 py-2 font-semibold hover:bg-fg/5">
                {t("getStarted")}
              </a>
            </li>
          </ul>
        </nav>
      )}
    </header>
  );
}
