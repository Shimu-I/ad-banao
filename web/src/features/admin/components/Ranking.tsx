import { addressOf } from "../address";
import type { Overview } from "../api";
import { useFormat } from "../format";
import { AccountBadges } from "./Badge";

/** People in order, each with a line that says why; the name opens their page. */
export function Ranking({ rows }: { rows: { user: Overview["top_users"][number]["user"]; text: string }[] }) {
  const { count } = useFormat();
  return (
    <ol className="flex flex-col gap-2">
      {rows.map(({ user, text }, index) => (
        <li key={user.id} className="flex items-center gap-3">
          <span className="w-6 text-right font-semibold text-fg-soft">{count(index + 1)}</span>
          <span className="flex min-w-0 flex-1 flex-col">
            <a
              href={addressOf(`users/${String(user.id)}`)}
              className="font-medium text-outline wrap-anywhere hover:underline"
            >
              {user.display_name}
            </a>
            <span className="text-caption text-fg-soft">{text}</span>
          </span>
          <AccountBadges user={{ role: "user", is_demo: user.is_demo }} />
        </li>
      ))}
    </ol>
  );
}
