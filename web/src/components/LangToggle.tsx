import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { setLang, type Lang } from "@/i18n";

export function LangToggle() {
  const { t, i18n } = useTranslation();
  const lang = (i18n.language === "bn" ? "bn" : "en") as Lang;
  const next: Lang = lang === "en" ? "bn" : "en";

  return (
    <Button
      variant="outline"
      size="sm"
      className="rounded-full font-sans"
      aria-label={t("aria.lang")}
      onClick={() => setLang(next)}
    >
      <span className={lang === "en" ? "font-bold" : "opacity-60"}>EN</span>
      <span aria-hidden>/</span>
      <span className={lang === "bn" ? "font-bold" : "opacity-60"}>বাংলা</span>
    </Button>
  );
}
