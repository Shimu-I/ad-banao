import { Moon, Sun } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { currentTheme, setTheme } from "@/shared/lib/theme";

import { IconButton } from "./IconButton";

/** The button that changes between light and dark; it shows the look it leads to. */
export function ThemeSwitch() {
  const { t } = useTranslation();
  const [theme, setShown] = useState(currentTheme);
  const next = theme === "dark" ? "light" : "dark";
  return (
    <IconButton
      label={t("aria.theme")}
      icon={next === "dark" ? Moon : Sun}
      data-testid="theme-toggle"
      onClick={() => {
        setTheme(next);
        setShown(next);
      }}
    />
  );
}
