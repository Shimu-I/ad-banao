import type { ReactNode } from "react";

import { ErrorState, Skeleton, SkeletonGroup } from "@/shared/ui";

import { useRenderSpec, type RenderSpec } from "../api";

/** Shows the editor once the render spec is there: without it nobody knows where the pieces of an ad go. */
export function RenderSpecGate({ children }: { children: (spec: RenderSpec) => ReactNode }) {
  const { data, error, isFetching, refetch } = useRenderSpec();
  if (data) return children(data);
  return (
    <main className="mx-auto max-w-2xl px-4 py-24">
      {error ? (
        <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} />
      ) : (
        <SkeletonGroup>
          <Skeleton className="h-10 w-2/3" />
          <Skeleton className="h-64" />
        </SkeletonGroup>
      )}
    </main>
  );
}
