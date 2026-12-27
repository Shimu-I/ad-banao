/** One page of a list from the API: `next_cursor` asks for the next page and is null on the last one. */
export type Page<T> = { items: T[]; next_cursor: string | null };

/** The most pages one list loads (10,000 rows), so a faulty server cannot keep the browser asking. */
const MAX_PAGES = 50;

/**
 * Every row of a list, page after page.
 *
 * @param load - Fetches one page from a path.
 * @param path - The list's path; it may have a query of its own.
 */
export async function allPages<T>(load: (path: string) => Promise<Page<T>>, path: string): Promise<T[]> {
  const first = `${path}${path.includes("?") ? "&" : "?"}limit=200`;
  const rows: T[] = [];
  let cursor: string | null = null;
  for (let count = 0; count < MAX_PAGES; count++) {
    const page: Page<T> = await load(cursor ? `${first}&cursor=${encodeURIComponent(cursor)}` : first);
    rows.push(...page.items);
    cursor = page.next_cursor;
    if (!cursor) break;
  }
  return rows;
}
