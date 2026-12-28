/** How long the browser may still read the file after the click that saves it. */
const READ_MS = 4000;

/** Saves a file to the person's device, as if they had clicked a download link. */
export function saveFile(file: Blob, name: string): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => {
    URL.revokeObjectURL(link.href);
  }, READ_MS);
}

/** The file name of an ad's picture, such as "mustard-oil-fb.png". Bangla letters stay. */
export function pictureName(product: string, size: string): string {
  const slug = product
    .toLowerCase()
    .replace(/[^a-z0-9\u0980-\u09ff]+/g, "-")
    .replace(/^-|-$/g, "");
  return `${slug || "ad"}-${size}.png`;
}
