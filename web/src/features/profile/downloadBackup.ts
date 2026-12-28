import { client } from "@/shared/api/client";
import i18n from "@/shared/i18n";

/** Downloads the person's backup ZIP; returns the sentence to show afterwards. */
export async function downloadBackup(): Promise<string> {
  try {
    const { data } = await client.GET("/api/v1/users/me/export", { parseAs: "blob" });
    const url = URL.createObjectURL(data as Blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `adbanao-backup-${new Date().toISOString().slice(0, 10)}.zip`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => {
      URL.revokeObjectURL(url);
    }, 10_000);
    return i18n.t("account.export.done");
  } catch {
    return i18n.t("account.export.failed");
  }
}
