import { Outlet } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";

/** The frame around every page. The old pages bring their own top bar, so it holds only the page for now. */
export function RootLayout() {
  return <Outlet />;
}

/** Shown for an address that no route knows. */
export function NotFound() {
  const { t } = useTranslation();
  return (
    <main className="mx-auto max-w-2xl px-4 py-24 text-center">
      <h1 className="text-4xl font-semibold">404</h1>
      <p className="mt-3 text-fg-soft">{t("notFound.body")}</p>
      <a href="/next/" className="mt-6 inline-block font-sans font-semibold text-outline underline">
        AdBanao
      </a>
    </main>
  );
}
