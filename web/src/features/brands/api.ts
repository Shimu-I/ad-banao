import { queryOptions, useMutation, useQuery } from "@tanstack/react-query";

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

/** The fields the form sends. A part of the profile that did not change is left out; the old list of fonts always is. */
export type BrandBody = Pick<Schemas["BrandCreate"], "name" | "primary_colors" | "secondary_colors" | "tone_notes"> &
  Partial<Omit<Schemas["BrandCreate"], "fonts">>;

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

/** Finds up to 5 colours in a logo: the file that was just chosen, else the one the brand has. */
export const useLogoColors = (brand: Brand | null) =>
  useMutation({
    mutationFn: async (picked: File | null): Promise<string[]> => {
      if (!picked && !brand?.logo_path) return [];
      const found = picked
        ? client.POST("/api/v1/brands/logo-colors", fileBody(await prepareForUpload(picked)))
        : client.GET(`${PATH}/logo/colors`, at(brand?.id ?? 0));
      return (await unwrap(found)).colors;
    },
  });

/** The address of a brand's logo; null when it has none. It changes with the brand, so no old logo is shown. */
export const logoUrl = ({ id, logo_path, updated_at }: Brand): string | null =>
  logo_path ? `${API_BASE}/brands/${String(id)}/logo?v=${encodeURIComponent(updated_at)}` : null;
