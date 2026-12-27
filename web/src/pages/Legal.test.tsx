import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import i18n from "@/shared/i18n";
import { Privacy } from "./Privacy";
import { Terms } from "./Terms";

afterEach(async () => {
  await i18n.changeLanguage("en");
});

const cases = [
  { name: "Terms", Page: Terms, en: "Terms of use", bn: "ব্যবহারের শর্ত", heading: "AdBanao কী" },
  { name: "Privacy", Page: Privacy, en: "Privacy notice", bn: "গোপনীয়তা নীতি", heading: "আমরা যা রাখি" },
];

describe("the notices in Bangla", () => {
  it.each(cases)("[UT-WEB-003] $name can be read in Bangla and switched back", async ({ Page, en, bn, heading }) => {
    render(<Page />);
    fireEvent.click(screen.getByTestId("lang-switch"));
    await screen.findByRole("heading", { level: 1, name: bn });
    expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
    fireEvent.click(screen.getByTestId("lang-switch"));
    await screen.findByRole("heading", { level: 1, name: en });
  });
});
