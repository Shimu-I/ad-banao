import { apiBase } from "@/lib/auth";

/** Download the person's backup ZIP; returns the sentence to show afterwards. */
export async function downloadBackup(): Promise<string> {
  try {
    const res = await fetch(apiBase() + "/users/me/export", { credentials: "include" });
    if (!res.ok) throw new Error(String(res.status));
    const url = URL.createObjectURL(await res.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = `adbanao-backup-${new Date().toISOString().slice(0, 10)}.zip`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 10000);
    return "Your backup is downloaded. Keep the file somewhere safe.";
  } catch {
    return "Could not make the backup. Please try again.";
  }
}
