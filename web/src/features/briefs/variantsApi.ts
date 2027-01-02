import { useMutation, useQuery } from "@tanstack/react-query";

import { ApiError, client, unwrap } from "@/shared/api/client";
import { finishedJob } from "@/shared/api/jobs";
import { queryClient } from "@/shared/api/queryClient";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components } from "@/shared/api/schema";

/** Three suggested ads for a brief, and the idea behind them. */
export type Design = components["schemas"]["DesignRead"];

/** One of the suggested ads. */
export type Variant = Design["variants"][number];

const suggestions = (briefId: number) => [...queryKeys.briefs.detail(briefId), "variants"] as const;

/** One brief. */
export const useBrief = (brief_id: number) =>
  useQuery({
    queryKey: queryKeys.briefs.detail(brief_id),
    queryFn: ({ signal }) =>
      unwrap(client.GET("/api/v1/briefs/{brief_id}", { params: { path: { brief_id } }, signal })),
    retry: (failures, error) => failures < 1 && !(error instanceof ApiError && error.status === 404),
  });

/** The newest suggestions for a brief; null when there are none from the last day. */
export const useVariants = (brief_id: number) =>
  useQuery({
    queryKey: suggestions(brief_id),
    queryFn: ({ signal }) =>
      unwrap(client.GET("/api/v1/briefs/{brief_id}/variants", { params: { path: { brief_id } }, signal })),
  });

/** Has three ads planned and drawn, then shows them. */
export const useMakeVariants = (brief_id: number) =>
  useMutation({
    mutationFn: async () => {
      const params = { path: { brief_id }, header: { prefer: "respond-async" } };
      const answer = await unwrap(client.POST("/api/v1/briefs/{brief_id}/variants", { params }));
      if ("job_id" in answer) await finishedJob(answer.job_id);
      await queryClient.invalidateQueries({ queryKey: suggestions(brief_id) });
    },
  });

/** Makes an ad from a suggestion. After a refusal the page asks which suggestions are left. */
export const usePickVariant = (brief_id: number) =>
  useMutation({
    mutationFn: ({ design_id, number }: { design_id: number; number: number }) => {
      const params = { path: { design_id, number } };
      return unwrap(client.POST("/api/v1/designs/{design_id}/variants/{number}/pick", { params }));
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: suggestions(brief_id) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.ads.all });
    },
  });
