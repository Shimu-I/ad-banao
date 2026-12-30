/** The query keys of one kind of record. */
function resourceKeys<Name extends string>(name: Name) {
  return {
    /** Everything about these records: use it to refresh all of it after a change. */
    all: [name] as const,
    /** One list; other filters are another entry of the cache. */
    list: (filters: Readonly<Record<string, unknown>> = {}) => [name, "list", filters] as const,
    /** One record. */
    detail: (id: number) => [name, "detail", id] as const,
  };
}

/**
 * Every TanStack Query key of the app, so a change refreshes exactly what it touched and no two features use the same
 * key for different data. A key starts with its record's name: `invalidateQueries({ queryKey: queryKeys.brands.all })`
 * covers the lists and the single brands.
 */
export const queryKeys = {
  me: ["me"] as const,
  renderSpec: ["render-spec"] as const,
  brands: resourceKeys("brands"),
  products: resourceKeys("products"),
  audiences: resourceKeys("audiences"),
  briefs: resourceKeys("briefs"),
  ads: resourceKeys("ads"),
  notifications: resourceKeys("notifications"),
  admin: resourceKeys("admin"),
};
