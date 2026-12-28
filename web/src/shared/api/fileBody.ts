/**
 * The options of a typed call that uploads one file:
 * `client.POST("/api/v1/brands/{brand_id}/logo", { params, ...fileBody(file) })`.
 */
export function fileBody(file: File) {
  const form = new FormData();
  form.append("file", file, file.name);
  // The API's document describes a file as text, so `body` only satisfies the types; the form is what is sent.
  return { body: { file: file.name }, bodySerializer: () => form };
}
