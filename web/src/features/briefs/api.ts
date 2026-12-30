import { queryOptions, useMutation, useQuery } from "@tanstack/react-query";

import { client, unwrap } from "@/shared/api/client";
import { useArchive, useRestore, useSave } from "@/shared/api/collection";
import { everyRow } from "@/shared/api/pages";
import { queryClient } from "@/shared/api/queryClient";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components } from "@/shared/api/schema";

type Schemas = components["schemas"];

/** An audience of the signed-in person. */
export type Audience = Schemas["AudienceRead"];

/** What the audience form sends. */
export type AudienceBody = Schemas["AudienceCreate"];

/** A brief of the signed-in person. On the page it goes by the name of its product. */
export type Brief = Schemas["BriefRead"] & { name: string };

/** The fields the brief form sends, besides the product. */
export type BriefBody = Omit<Schemas["BriefCreate"], "product_id">;

/** The form as the server filled it in from free words. */
export type BriefDraft = Schemas["BriefDraftRead"];

/** What saving a brief takes: the price belongs to the product, so a changed one is saved there first. */
export interface BriefToSave {
  productId: number;
  /** The prices as they were typed; null when they did not change. */
  prices: { price: string; original_price: string | null } | null;
  fields: BriefBody;
}

const AUDIENCE = "/api/v1/audiences/{audience_id}";
const BRIEF = "/api/v1/briefs/{brief_id}";
const audienceAt = (audience_id: number) => ({ params: { path: { audience_id } } });
const briefAt = (brief_id: number) => ({ params: { path: { brief_id } } });
const everything = (cursor: string | undefined) => ({ query: { include_archived: true, limit: 200, cursor } });
const named = (brief: Schemas["BriefRead"]): Brief => ({ ...brief, name: brief.product_name });

const audiencesQuery = queryOptions({
  queryKey: queryKeys.audiences.list({ include_archived: true }),
  queryFn: ({ signal }) =>
    everyRow((cursor) => unwrap(client.GET("/api/v1/audiences", { params: everything(cursor), signal }))),
});

const briefsQuery = queryOptions({
  queryKey: queryKeys.briefs.list({ include_archived: true }),
  queryFn: async ({ signal }) => {
    const briefs = await everyRow((cursor) =>
      unwrap(client.GET("/api/v1/briefs", { params: everything(cursor), signal })),
    );
    return briefs.map(named);
  },
});

/** Every audience of the signed-in person, the archived ones too. */
export const useAudiences = () => useQuery(audiencesQuery);

/** Archives an audience; the page shows it at once. */
export const useArchiveAudience = () =>
  useArchive<Audience>(audiencesQuery.queryKey, (id) => unwrap(client.POST(`${AUDIENCE}/archive`, audienceAt(id))));

/** Restores an archived audience. */
export const useRestoreAudience = () =>
  useRestore<Audience>(audiencesQuery.queryKey, (id) => unwrap(client.POST(`${AUDIENCE}/restore`, audienceAt(id))));

/** Saves the audience form. */
export const useSaveAudience = (audience: Audience | null) =>
  useSave<Audience, AudienceBody>(audiencesQuery.queryKey, audience, {
    create: (body) => unwrap(client.POST("/api/v1/audiences", { body })),
    update: (id, body) => unwrap(client.PATCH(AUDIENCE, { ...audienceAt(id), body })),
  });

/** Every brief of the signed-in person, the archived ones too. */
export const useBriefs = () => useQuery(briefsQuery);

/** Archives a brief; the page shows it at once. */
export const useArchiveBrief = () =>
  useArchive<Brief>(briefsQuery.queryKey, async (id) =>
    named(await unwrap(client.POST(`${BRIEF}/archive`, briefAt(id)))),
  );

/** Restores an archived brief. */
export const useRestoreBrief = () =>
  useRestore<Brief>(briefsQuery.queryKey, async (id) =>
    named(await unwrap(client.POST(`${BRIEF}/restore`, briefAt(id)))),
  );

async function savePrices({ productId, prices }: BriefToSave): Promise<void> {
  if (!prices) return;
  const params = { path: { product_id: productId } };
  await unwrap(client.PATCH("/api/v1/products/{product_id}", { params, body: prices }));
  void queryClient.invalidateQueries({ queryKey: queryKeys.products.all });
}

/** Saves the brief form: a changed price in the product, then the brief. The product is chosen once. */
export const useSaveBrief = (brief: Brief | null) =>
  useSave<Brief, BriefToSave>(briefsQuery.queryKey, brief, {
    create: async (form) => {
      await savePrices(form);
      const body = { ...form.fields, product_id: form.productId };
      return named(await unwrap(client.POST("/api/v1/briefs", { body })));
    },
    update: async (id, form) => {
      await savePrices(form);
      return named(await unwrap(client.PATCH(BRIEF, { ...briefAt(id), body: form.fields })));
    },
  });

/** Has the form filled in from the seller's own words; nothing is stored. */
export const useDraftBrief = () =>
  useMutation({
    mutationFn: (body: Schemas["BriefDraftRequest"]) => unwrap(client.POST("/api/v1/briefs/draft", { body })),
  });
