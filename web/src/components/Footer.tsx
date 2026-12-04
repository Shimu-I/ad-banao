import { useTranslation } from "react-i18next";

export function Footer() {
  const { t } = useTranslation();
  return (
    <footer className="border-t border-line bg-bg2">
      <p className="mx-auto max-w-6xl px-4 py-8 font-sans text-sm text-fg-soft sm:px-6">{t("foot")}</p>
    </footer>
  );
}
