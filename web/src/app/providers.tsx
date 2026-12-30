import { QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { queryClient } from "@/shared/api/queryClient";
import { ToastProvider } from "@/shared/ui";

import { ErrorBoundary } from "./ErrorBoundary";

/** Everything the pages need around them: the error boundary, the cache of server data and the short messages. */
export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ToastProvider>{children}</ToastProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
