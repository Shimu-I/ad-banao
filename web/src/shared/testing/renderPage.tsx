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

/** What was sent: the JSON, or for an upload how many files (jsdom loses their names on the way). */
async function sentBody(request: Request): Promise<unknown> {
  const text = await request.text();
  if (request.headers.get("Content-Type")?.startsWith("multipart/form-data"))
    return { files: text.split("filename=").length - 1 };
  return text ? JSON.parse(text) : null;
}

/** The error body of the API. */
export const refusal = (code: string, message: string, details: unknown = null) => ({
  error: { code, message, details, request_id: "req-1" },
});

/**
 * Stands in for the API.
 *
 * @param answers - For "POST /auth/login" and so on, the answers in turn; the last one is given again. A promise is an
 *   answer that takes its time.
 * @returns The calls made so far, with what they sent.
 */
export function fakeApi(answers: Record<string, (Answer | Promise<Answer>)[]>): { call: string; body: unknown }[] {
  const calls: { call: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const call = `${request.method} ${new URL(request.url).pathname.replace("/api/v1", "")}`;
    calls.push({ call, body: await sentBody(request) });
    const queue = answers[call] ?? [];
    const [status, body] = (await (queue.length > 1 ? queue.shift() : queue[0])) ?? [500];
    return new Response(status === 204 ? null : JSON.stringify(body ?? null), { status });
  });
  return calls;
}

/**
 * Shows one page of a feature at an address, inside the providers of the app.
 *
 * @param path - The route of a page whose address holds an id, such as "/ads/$adId".
 * @returns The addresses the page opened.
 */
export async function renderPage(Page: () => ReactNode, address = "/", path = "/"): Promise<string[]> {
  const opened: string[] = [];
  registerNavigator((to) => opened.push(to));
  const root = createRootRoute();
  const page = createRoute({ getParentRoute: () => root, path, component: Page });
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
