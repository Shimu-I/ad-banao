import { Copy } from "lucide-react";
import { useRef } from "react";
import { useTranslation } from "react-i18next";

import { Button, Select, Textarea, useToast } from "@/shared/ui";

import { type PlatformId, PLATFORMS } from "../postText";
import { copyText } from "../share";

/** Props of {@link PostText}. */
export interface PostTextProps {
  platform: PlatformId;
  onPlatform: (platform: PlatformId) => void;
  text: string;
}

/** The words to post beside the picture. They are changed in the editor, because they belong to a version of the ad. */
export function PostText({ platform, onPlatform, text }: PostTextProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const box = useRef<HTMLTextAreaElement>(null);

  const copy = async () => {
    if (await copyText(text)) toast(t("ads.copied"), "success");
    else {
      box.current?.select();
      toast(t("ads.copyRefused"), "error");
    }
  };

  return (
    <section aria-labelledby="post" className="flex flex-col gap-3 rounded-card border border-line bg-surface p-4">
      <h2 id="post" className="text-heading font-semibold">
        {t("ads.post")}
      </h2>
      <Select
        label={t("ads.platform")}
        value={platform}
        onChange={(event) => {
          onPlatform(event.target.value as PlatformId);
        }}
        data-testid="post-platform"
      >
        {PLATFORMS.map(({ id, label }) => (
          <option key={id} value={id}>
            {label}
          </option>
        ))}
      </Select>
      <Textarea
        ref={box}
        label={t("ads.postText")}
        hint={t("ads.postHint")}
        readOnly
        rows={10}
        value={text}
        data-testid="post-text"
      />
      <Button variant="secondary" className="self-start" onClick={() => void copy()} data-testid="post-copy">
        <Copy aria-hidden="true" className="size-4" />
        {t("ads.copy")}
      </Button>
    </section>
  );
}
