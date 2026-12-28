import { queryOptions, useQuery } from "@tanstack/react-query";

import { API_BASE, client, unwrap } from "@/shared/api/client";
import { useArchive, useRestore, useSave } from "@/shared/api/collection";
import { fileBody } from "@/shared/api/fileBody";
import { everyRow } from "@/shared/api/pages";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components } from "@/shared/api/schema";
import { prepareForUpload } from "@/shared/lib/photoPrep";

type Schemas = components["schemas"];

/** A brand of the signed-in person. */
export type Brand = Schemas["BrandRead"];

/** The fields the form sends; the fonts are not among them, so a change leaves them alone. */
export type BrandBody = Omit<Schemas["BrandCreate"], "fonts">;

const PATH = "/api/v1/brands/{brand_id}";
const at = (brand_id: number) => ({ params: { path: { brand_id } } });

const brandsQuery = queryOptions({
  queryKey: queryKeys.brands.list({ include_archived: true }),
  queryFn: ({ signal }) =>
    everyRow((cursor) =>
      unwrap(
        client.GET("/api/v1/brands", { params: { query: { include_archived: true, limit: 200, cursor } }, signal }),
      ),
    ),
});

/** Every brand of the signed-in person, the archived ones too. */
export const useBrands = () => useQuery(brandsQuery);

/** Archives a brand; the page shows it at once. */
export const useArchiveBrand = () =>
  useArchive<Brand>(brandsQuery.queryKey, (id) => unwrap(client.POST(`${PATH}/archive`, at(id))));

/** Restores an archived brand. */
export const useRestoreBrand = () =>
  useRestore<Brand>(brandsQuery.queryKey, (id) => unwrap(client.POST(`${PATH}/restore`, at(id))));

/** Saves the brand form and its logo. */
export const useSaveBrand = (brand: Brand | null) =>
  useSave<Brand, BrandBody>(brandsQuery.queryKey, brand, {
    create: (body) => unwrap(client.POST("/api/v1/brands", { body })),
    update: (id, body) => unwrap(client.PATCH(PATH, { ...at(id), body })),
    upload: async (id, picture) => {
      const file = await prepareForUpload(picture);
      const { brand: row, warnings } = await unwrap(client.POST(`${PATH}/logo`, { ...at(id), ...fileBody(file) }));
      return { row, warnings };
    },
  });

/** The address of a brand's logo; null when it has none. It changes with the brand, so no old logo is shown. */
export const logoUrl = ({ id, logo_path, updated_at }: Brand): string | null =>
  logo_path ? `${API_BASE}/brands/${String(id)}/logo?v=${encodeURIComponent(updated_at)}` : null;
