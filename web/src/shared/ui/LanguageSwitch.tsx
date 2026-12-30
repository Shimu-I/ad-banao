import { useTranslation } from "react-i18next";

import { setLang } from "@/shared/i18n";

import { Button } from "./Button";

/** The button that changes between English and Bangla; it is named in the language it leads to. */
export function LanguageSwitch({ "data-testid": testId = "lang-toggle" }: { "data-testid"?: string }) {
  const { i18n } = useTranslation();
  const next = i18n.language === "bn" ? "en" : "bn";
  return (
    <Button
      variant="ghost"
      lang={next}
      data-testid={testId}
      onClick={() => {
        setLang(next);
      }}
    >
      {next === "bn" ? "বাংলা" : "English"}
    </Button>
  );
}
