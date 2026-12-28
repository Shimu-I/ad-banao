import type { ReactNode } from "react";

import { ErrorState, Skeleton, SkeletonGroup } from "@/shared/ui";

/** The parts of a query that {@link Loaded} needs. */
export interface LoadingQuery<Data> {
  data: Data | undefined;
  error: unknown;
  isFetching: boolean;
  refetch: () => unknown;
}

/** Shows what a query brought; grey shapes until then, and another try when it failed. */
export function Loaded<Data>({ query, children }: { query: LoadingQuery<Data>; children: (data: Data) => ReactNode }) {
  if (query.data !== undefined) return children(query.data);
  if (query.error)
    return <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} />;
  return (
    <SkeletonGroup>
      {["one", "two", "three"].map((key) => (
        <Skeleton key={key} className="h-24 rounded-card" />
      ))}
    </SkeletonGroup>
  );
}
