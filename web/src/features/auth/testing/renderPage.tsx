import { QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { registerNavigator } from "@/shared/lib/nav";
import { ToastProvider } from "@/shared/ui";

/** One answer of the stand-in API: the status and the JSON body. */
export type Answer = [status: number, body?: unknown];

/** The error body of the API. */
export const refusal = (code: string, message: string, details: unknown = null) => ({
  error: { code, message, details, request_id: "req-1" },
});

/**
 * Stands in for the API.
 *
 * @param answers - For "POST /auth/login" and so on, the answers in turn; the last one is given again.
 * @returns The calls made so far, with their JSON bodies.
 */
export function fakeApi(answers: Record<string, Answer[]>): { call: string; body: unknown }[] {
  const calls: { call: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const call = `${request.method} ${new URL(request.url).pathname.replace("/api/v1", "")}`;
    const text = await request.text();
    calls.push({ call, body: text ? JSON.parse(text) : null });
    const queue = answers[call] ?? [];
    const [status, body] = (queue.length > 1 ? queue.shift() : queue[0]) ?? [500];
    return new Response(status === 204 ? null : JSON.stringify(body ?? null), { status });
  });
  return calls;
}

/**
 * Shows one page of the feature at an address, inside the providers of the app.
 *
 * @returns The addresses the page opened.
 */
export async function renderPage(Page: () => ReactNode, address = "/"): Promise<string[]> {
  const opened: string[] = [];
  registerNavigator((to) => opened.push(to));
  const root = createRootRoute();
  const page = createRoute({ getParentRoute: () => root, path: "/", component: Page });
  const router = createRouter({
    routeTree: root.addChildren([page]),
    history: createMemoryHistory({ initialEntries: [address] }),
  });
  await router.load();
  render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <RouterProvider router={router as never} />
      </ToastProvider>
    </QueryClientProvider>,
  );
  return opened;
}
