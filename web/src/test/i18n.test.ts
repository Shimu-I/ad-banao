/**
 * Every word the app shows comes from shared/i18n/locales (P4-11). `locales.test.ts` compares the two languages; this file
 * reads the source: no text written into a page, and no key that the locales do not have.
 */
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, sep } from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";

import { en } from "@/shared/i18n/locales/en";

const require = createRequire(import.meta.url);
const src = join(dirname(require.resolve("../../package.json")), "src");

/** Files whose words are not the interface: each with its reason. */
const NOT_INTERFACE = [
  "features/ads/postText.ts", // the post is written in the language of the ad, not of the page
  "features/home/adDemo.ts", // the words of the sample ads, in the language of the sample
  "shared/api/client.ts", // the message of an ApiError is for the log; errorSentence chooses what a person reads
  "shared/api/errorSentence.ts",
  "pages/Privacy.tsx", // the notices are whole documents, kept side by side in both languages
  "pages/Terms.tsx",
  "pages/hero-new/", // a second hero that no page links to, kept until the user decides (LEFTOVERS, P4-05)
  "pages/home-archive/",
];
/** Names and signs that are the same in both languages. */
const SAME_EVERYWHERE = [
  "AdBanao",
  "a.",
  "English",
  "বাংলা",
  "Facebook",
  "WhatsApp",
  "Facebook Reels",
  "Instagram Reels",
];
/** The words on the sample ad of the feature cards, in the language the visitor picks for the sample. */
const SAMPLE_AD = ["Classic Panjabi", "Premium Cotton · ৳1,299", "ক্লাসিক পাঞ্জাবি", "প্রিমিয়াম কটন · ৳১,২৯৯"];
const TEXT_ATTRIBUTES = ["alt", "aria-label", "hint", "label", "placeholder", "title"];

const sources = readdirSync(src, { recursive: true, encoding: "utf-8" })
  .map((file) => file.split(sep).join("/"))
  .filter((file) => /\.tsx?$/.test(file) && !/\.test\.|\.d\.ts$|(^|\/)(test|testing|locales)\//.test(file))
  .filter((file) => !NOT_INTERFACE.some((skipped) => file.startsWith(skipped)));

const parse = (code: string, name = "example.tsx") =>
  ts.createSourceFile(
    name,
    code,
    ts.ScriptTarget.Latest,
    true,
    name.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
  );

/** The fixed parts of a string or a template. */
function wordsOf(node: ts.Node): string[] {
  if (ts.isStringLiteralLike(node)) return [node.text];
  if (ts.isTemplateExpression(node)) return [node.head.text, ...node.templateSpans.map((span) => span.literal.text)];
  return [];
}

/** Whether what this expression gives is shown: it is a child of an element, or an attribute that people read. */
function isShown(node: ts.Node): boolean {
  let at = node;
  for (;;) {
    const { parent } = at;
    if (ts.isJsxAttribute(parent)) return TEXT_ATTRIBUTES.includes(parent.name.getText());
    if (ts.isJsxExpression(parent)) {
      if (!ts.isJsxAttribute(parent.parent)) return true;
    } else if (ts.isConditionalExpression(parent)) {
      if (parent.condition === at) return false;
    } else if (ts.isBinaryExpression(parent)) {
      const { kind } = parent.operatorToken;
      const joins = [
        ts.SyntaxKind.PlusToken,
        ts.SyntaxKind.BarBarToken,
        ts.SyntaxKind.QuestionQuestionToken,
        ts.SyntaxKind.AmpersandAmpersandToken,
      ];
      if (!joins.includes(kind)) return false;
    } else if (
      !ts.isParenthesizedExpression(parent) &&
      !ts.isTemplateSpan(parent) &&
      !ts.isTemplateExpression(parent)
    ) {
      return false;
    }
    at = parent;
  }
}

/** A sentence for people, wherever it stands: a capital letter, then more words. Errors for developers do not count. */
function isSentence(node: ts.Node, text: string): boolean {
  if (!/^\p{Lu}[\p{L}’']* \p{Ll}/u.test(text.trim())) return false;
  const call = node.parent;
  if (ts.isNewExpression(call)) return !call.expression.getText().endsWith("Error");
  return !(ts.isCallExpression(call) && call.expression.kind === ts.SyntaxKind.SuperKeyword);
}

/** Text written straight into the code, as "line: text". */
function writtenText(file: ts.SourceFile): string[] {
  const found: string[] = [];
  const visit = (node: ts.Node) => {
    const words = ts.isJsxText(node) ? [node.text] : wordsOf(node);
    const shown = words.length > 0 && (ts.isJsxText(node) || isShown(node));
    for (const raw of words) {
      const text = raw.trim();
      if (!/\p{L}/u.test(text) || [...SAME_EVERYWHERE, ...SAMPLE_AD].includes(text)) continue;
      if (shown || isSentence(node, text))
        found.push(`${String(file.getLineAndCharacterOfPosition(node.getStart()).line + 1)}: ${text}`);
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
  return found;
}

/** Keys asked for with t("…") that the locales do not have; of a key built from parts, its beginning is looked up. */
function unknownKeys(file: ts.SourceFile): string[] {
  const keys = Object.keys(en);
  const found: string[] = [];
  const visit = (node: ts.Node) => {
    if (ts.isCallExpression(node) && /(^|\.)t$/.test(node.expression.getText()) && node.arguments.length) {
      const [key] = node.arguments;
      if (ts.isStringLiteralLike(key) && !keys.includes(key.text)) found.push(key.text);
      if (ts.isTemplateExpression(key) && !keys.some((known) => known.startsWith(key.head.text)))
        found.push(key.getText());
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
  return found;
}

const inEveryFile = (look: (file: ts.SourceFile) => string[]) =>
  sources.flatMap((name) => look(parse(readFileSync(join(src, name), "utf-8"), name)).map((what) => `${name}:${what}`));

describe("the words of the app", () => {
  it("[UT-WEB-003] finds text written into a page, and leaves code alone", () => {
    const code = `
      const Page = ({ open }) => (
        <main className="not shown" title="Shown title" aria-label={open ? "Shown name" : t("ui.close")}>
          Shown text {open === "no" ? "Shown word" : \`Shown \${n}\`} AdBanao 404 <p>{t("ui.close")}</p>
        </main>
      );
      toast("Could not save it.");
      throw new Error("Not for people");`;
    expect(writtenText(parse(code)).map((line) => line.replace(/^\d+: /, ""))).toEqual([
      "Shown title",
      "Shown name",
      "Shown text",
      "Shown word",
      "Shown",
      "AdBanao 404",
      "Could not save it.",
    ]);
  });

  it("[UT-WEB-003] finds a key that no locale has", () => {
    expect(
      unknownKeys(parse('t("ui.close"); i18n.t("no.such"); t(`ads.check.${name}`); t(`nowhere.${name}`);')),
    ).toEqual(["no.such", "`nowhere.${name}`"]);
  });

  it("[UT-WEB-003] no page has text of its own", () => {
    expect(sources.length).toBeGreaterThan(100);
    expect(inEveryFile(writtenText)).toEqual([]);
  });

  it("[UT-WEB-003, REG-040] every key a page asks for is in the locales", () => {
    expect(inEveryFile(unknownKeys)).toEqual([]);
  });
});
