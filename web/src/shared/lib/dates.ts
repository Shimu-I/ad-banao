/**
 * A moment for reading, such as "28 Dec 2026", in the language of the page.
 *
 * @param moment - The API's time, such as "2026-12-28T07:00:00Z".
 * @param withTime - Adds the time of day.
 */
export const formatDate = (moment: string, lang: string, withTime = false): string =>
  new Intl.DateTimeFormat(lang === "bn" ? "bn-BD" : "en-GB", {
    dateStyle: "medium",
    ...(withTime ? { timeStyle: "short" } : {}),
  }).format(new Date(moment));
