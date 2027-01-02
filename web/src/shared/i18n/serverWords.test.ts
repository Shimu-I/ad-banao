import { afterEach, describe, expect, it } from "vitest";

import contract from "../../../../tests/contract/messages.json";
import i18n from ".";
import { bn } from "./locales/bn";
import { en } from "./locales/en";
import { type FindingWords, findingText, serverText } from "./serverWords";

type Texts = Partial<Record<string, string>>;
const TEXTS: Record<string, Texts> = { en, bn };
const names = (text: string) => [...text.matchAll(/{{(\w+)}}/g)].map(([, name = ""]) => name).sort();

afterEach(() => i18n.changeLanguage("en"));

describe("the server's sentences", () => {
  it("have a text in both languages, with the same values", () => {
    const wrong: string[] = [];
    for (const [code, template] of Object.entries(contract.sentences)) {
      const values = [...template.matchAll(/(?<!{){(\w+)(?:!r)?}/g)].map(([, name]) => name).sort();
      for (const [lang, texts] of Object.entries(TEXTS)) {
        const text = texts[`server.${code}`];
        if (!text || names(text).join() !== values.join()) wrong.push(`${lang} ${code}`);
      }
    }
    for (const [code, keys] of Object.entries<string[]>(contract.findings)) {
      for (const [lang, texts] of Object.entries(TEXTS)) {
        const text = texts[`server.finding.${code}`];
        const advice = contract.no_advice.includes(code) ? "" : texts[`server.finding.${code}.advice`];
        const known = [text, advice].every(
          (one) => one !== undefined && names(one).every((name) => keys.includes(name)),
        );
        if (!known) wrong.push(`${lang} finding ${code}`);
      }
    }
    for (const part of contract.parts)
      for (const [lang, texts] of Object.entries(TEXTS))
        if (!texts[`server.part.${part}`]) wrong.push(`${lang} part ${part}`);
    expect(wrong).toEqual([]);
  });

  it("are not English in the Bangla list", () => {
    const keys = Object.keys(bn).filter((key) => key.startsWith("server."));
    expect(keys.length).toBeGreaterThan(200);
    expect(keys.filter((key) => !/[\u0980-\u09ff]/.test((bn as Texts)[key] ?? ""))).toEqual([
      "server.form.field_problem",
    ]); // only its two values
  });

  it("are said in the page's language", async () => {
    const words = { code: "image.too_large", values: { most: 15 } };
    expect(serverText("The image is larger than 15 MB.", words)).toBe("The image is larger than 15 MB.");
    await i18n.changeLanguage("bn");
    expect(serverText("The image is larger than 15 MB.", words)).toMatch(/১৫ MB/);
  });

  it("stay as the server wrote them when the code is unknown or missing", async () => {
    await i18n.changeLanguage("bn");
    expect(serverText("Brand new sentence.", { code: "not.known", values: {} })).toBe("Brand new sentence.");
    expect(serverText("An older answer.", null)).toBe("An older answer.");
    expect(serverText("An older server.", undefined)).toBe("An older server.");
  });

  it("can hold another sentence and the name of a part", async () => {
    await i18n.changeLanguage("bn");
    const text = serverText("price: price is missing", {
      code: "form.field_problem",
      values: { field: "price", problem: { code: "price.missing", values: {} } },
    });
    expect(text).not.toMatch(/[a-z]/);
  });
});

describe("the findings of a check", () => {
  const check = (code: string | null, values: Record<string, unknown> | null): FindingWords => ({
    code,
    values,
    message: "English message.",
    suggestion: "English advice.",
  });

  it("name the pieces of the ad", async () => {
    const found = check("contrast_low", { pieces: ["headline", "extra text 2"] });
    expect(findingText(found).message).toMatch(/headline, extra text 2/);
    await i18n.changeLanguage("bn");
    expect(findingText(found).message).toMatch(/শিরোনাম, .*২/);
    expect(findingText(found).suggestion).not.toMatch(/[a-z]/i);
  });

  it("say what differs from the product", async () => {
    await i18n.changeLanguage("bn");
    const found = check("price_differs", {
      price: { on_ad: "৳৪৫০", product: "৳৫০০" },
      unit: { on_ad: "", product: "1 kg" },
    });
    const { message } = findingText(found);
    expect(message).toMatch(/৳৪৫০/);
    expect(message).toMatch(/৳৫০০/);
    expect(message).not.toMatch(/undefined|{{/);
  });

  it("stay English for a check from an older version", async () => {
    await i18n.changeLanguage("bn");
    expect(findingText(check(null, null))).toEqual({
      message: "English message.",
      suggestion: "English advice.",
      ours: false,
    });
  });
});
