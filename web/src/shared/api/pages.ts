/** One page of a list from the API: `next_cursor` asks for the next page and is null on the last one. */
export type Page<T> = { items: T[]; next_cursor: string | null };

/** The most pages one list loads (10,000 rows), so a faulty server cannot keep the browser asking. */
const MAX_PAGES = 50;

/**
 * Every row of a list, page after page.
 *
 * @param load - Fetches the page after a cursor; without one, the first.
 */
export async function everyRow<T>(load: (cursor?: string) => Promise<Page<T>>): Promise<T[]> {
  const rows: T[] = [];
  let cursor: string | undefined;
  for (let count = 0; count < MAX_PAGES; count++) {
    const page = await load(cursor);
    rows.push(...page.items);
    if (!page.next_cursor) break;
    cursor = page.next_cursor;
  }
  return rows;
}

/**
 * {@link everyRow} for the old pages, which call the API by path. TODO(P4-12): remove with them.
 *
 * @param load - Fetches one page from a path.
 * @param path - The list's path; it may have a query of its own.
 */
export function allPages<T>(load: (path: string) => Promise<Page<T>>, path: string): Promise<T[]> {
  const first = `${path}${path.includes("?") ? "&" : "?"}limit=200`;
  return everyRow((cursor) => load(cursor ? `${first}&cursor=${encodeURIComponent(cursor)}` : first));
}
