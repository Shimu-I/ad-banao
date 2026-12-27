import { QueryClient } from "@tanstack/react-query";

/** The one cache of server data. The route guards read it too, so it lives outside React. */
export const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 30_000 } } });
