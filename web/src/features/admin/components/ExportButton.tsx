import { useMutation } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useTranslation } from "react-i18next";

import { saveFile } from "@/shared/lib/saveFile";
import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, useToast } from "@/shared/ui";

/** Props of {@link ExportButton}. */
export interface ExportButtonProps {
  label: string;
  /** Fetches the file with the filters of the page. */
  load: () => Promise<Blob>;
  fileName: string;
  "data-testid": string;
}

/** Downloads what the page lists, every page of it, as a CSV file. */
export function ExportButton({ label, load, fileName, "data-testid": testId }: ExportButtonProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const save = useMutation({
    mutationFn: load,
    onSuccess: (file) => {
      saveFile(file, fileName);
      toast(t("admin.exported"), "success");
    },
    onError: (error) => {
      toast(errorText(error), "error");
    },
  });
  return (
    <Button
      variant="secondary"
      loading={save.isPending}
      data-testid={testId}
      onClick={() => {
        save.mutate();
      }}
    >
      {save.isPending ? null : <Download aria-hidden="true" className="size-5" />}
      {label}
    </Button>
  );
}
