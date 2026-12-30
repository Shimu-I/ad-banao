import axe from "axe-core";

/**
 * The accessibility problems axe-core finds in the page of a component test, as "rule: element" lines.
 * Contrast is left out, because jsdom does not draw: shared/ui/tokens.test.ts checks the colours. The page-level rules
 * are out too, because a component is not a page.
 */
export async function accessibilityProblems(): Promise<string[]> {
  const { violations } = await axe.run(document.body, {
    rules: { "color-contrast": { enabled: false }, region: { enabled: false } },
  });
  return violations.flatMap(({ id, nodes }) => nodes.map((node) => `${id}: ${node.html}`));
}
