import { queryOptions, useQuery } from "@tanstack/react-query";

import { API_BASE, client, unwrap } from "@/shared/api/client";
import { useArchive, useRestore, useSave } from "@/shared/api/collection";
import { fileBody } from "@/shared/api/fileBody";
import { everyRow } from "@/shared/api/pages";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components } from "@/shared/api/schema";
import { prepareForUpload } from "@/shared/lib/photoPrep";

type Schemas = components["schemas"];

/** A product of the signed-in person. */
export type Product = Schemas["ProductRead"];

/** The fields the form sends; the specs are not among them, so a change leaves them alone. */
export type ProductBody = Omit<Schemas["ProductCreate"], "brand_id" | "specs">;

const PATH = "/api/v1/products/{product_id}";
const at = (product_id: number) => ({ params: { path: { product_id } } });

const productsQuery = queryOptions({
  queryKey: queryKeys.products.list({ include_archived: true }),
  queryFn: ({ signal }) =>
    everyRow((cursor) =>
      unwrap(
        client.GET("/api/v1/products", { params: { query: { include_archived: true, limit: 200, cursor } }, signal }),
      ),
    ),
});

/** Every product of the signed-in person, the archived ones too. */
export const useProducts = () => useQuery(productsQuery);

/** Archives a product; the page shows it at once. */
export const useArchiveProduct = () =>
  useArchive<Product>(productsQuery.queryKey, (id) => unwrap(client.POST(`${PATH}/archive`, at(id))));

/** Restores an archived product. */
export const useRestoreProduct = () =>
  useRestore<Product>(productsQuery.queryKey, (id) => unwrap(client.POST(`${PATH}/restore`, at(id))));

/** Saves the product form and its photo. The brand is chosen once, when the product is made. */
export const useSaveProduct = (product: Product | null) =>
  useSave<Product, { brandId: number; fields: ProductBody }>(productsQuery.queryKey, product, {
    create: ({ brandId, fields }) =>
      unwrap(client.POST("/api/v1/products", { body: { ...fields, brand_id: brandId } })),
    update: (id, { fields }) => unwrap(client.PATCH(PATH, { ...at(id), body: fields })),
    upload: async (id, picture) => {
      const file = await prepareForUpload(picture);
      const { product: row, warnings } = await unwrap(client.POST(`${PATH}/image`, { ...at(id), ...fileBody(file) }));
      return { row, warnings };
    },
  });

/** The address of a product's photo; null when it has none. It changes with the product, so no old photo is shown. */
export const photoUrl = ({ id, image_path, updated_at }: Product): string | null =>
  image_path ? `${API_BASE}/products/${String(id)}/photo?v=${encodeURIComponent(updated_at)}` : null;
