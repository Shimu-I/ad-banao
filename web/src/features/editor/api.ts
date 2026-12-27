import { queryOptions, useQuery } from "@tanstack/react-query";

import { client, unwrap } from "@/shared/api/client";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components } from "@/shared/api/schema";

/** What the server's renderer can draw and where it puts things. */
export type RenderSpec = components["schemas"]["RenderSpec"];

/** The size of an ad, such as "fb". */
export type AdSize = components["schemas"]["AdSize"];

/** A saved ad with the changes to show on it. */
export type PreviewChange = components["schemas"]["AdPreview"];

const renderSpecQuery = queryOptions({
  queryKey: queryKeys.renderSpec,
  queryFn: () => unwrap(client.GET("/api/v1/render/spec")),
  staleTime: Infinity, // it changes only with a deploy, and an open editor must not change under the person's hands
});

/** The render spec, asked for once per visit. */
export const useRenderSpec = () => useQuery(renderSpecQuery);

/**
 * The ad as the server would draw it with these changes, as a small PNG. Nothing is saved.
 *
 * @throws ApiError when the changes could not be saved either, or there were too many previews (429).
 */
export const drawPreview = (change: PreviewChange): Promise<Blob> =>
  unwrap(client.POST("/api/v1/render/preview", { body: change, parseAs: "blob" }));
