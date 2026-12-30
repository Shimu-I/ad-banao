import { Pencil } from "lucide-react";
import { type ReactNode, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { cn } from "@/shared/lib/utils";
import { Button, buttonStyles, Notice, Textarea } from "@/shared/ui";

import { type BriefDraft, useDraftBrief } from "../api";
import type { BriefBox } from "../schemas";

const MAX_WORDS = 1000;

/** A line that leads to a box of the form. */
export interface BoxLink {
  box: BriefBox;
  text: string;
}

/** Props of {@link BriefWords}. */
export interface BriefWordsProps {
  /** The product that is already chosen. */
  productId: number | undefined;
  /** What was filled in and not changed since. */
  chips: BoxLink[];
  /** What is still needed. */
  questions: BoxLink[];
  onDraft: (draft: BriefDraft) => void;
  /** Goes to a box of the form. */
  onGo: (box: BriefBox) => void;
}

/** The ad in the seller's own words, what was understood from them, and what is still needed. */
export function BriefWords({ productId, chips, questions, onDraft, onGo }: BriefWordsProps) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const draft = useDraftBrief();
  const [text, setText] = useState("");
  const words = useRef<HTMLTextAreaElement>(null);

  const read = () => {
    if (text.trim())
      draft.mutate({ text, ...(productId === undefined ? {} : { product_id: productId }) }, { onSuccess: onDraft });
    else words.current?.focus();
  };

  return (
    <section className="flex flex-col gap-3 border-b border-line pb-4">
      <Textarea
        ref={words}
        label={t("briefs.words")}
        hint={t("briefs.wordsHint")}
        maxLength={MAX_WORDS}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
        }}
        data-testid="brief-words"
      />
      <Button variant="secondary" loading={draft.isPending} onClick={read} data-testid="brief-draft">
        {t("briefs.fill")}
      </Button>
      <Notice tone="error">{errorText(draft.error)}</Notice>
      <Notice tone="info">
        {draft.data ? t(draft.data.inferred_fields.length ? "briefs.check" : "briefs.nothing") : ""}
      </Notice>
      <Links
        title={t("briefs.filled")}
        links={chips}
        onGo={onGo}
        icon={<Pencil aria-hidden="true" className="size-4" />}
      />
      <Links title={t("briefs.needed")} links={questions} onGo={onGo} />
    </section>
  );
}

interface LinksProps extends Pick<BriefWordsProps, "onGo"> {
  title: string;
  links: BoxLink[];
  icon?: ReactNode;
}

function Links({ title, links, onGo, icon }: LinksProps) {
  const heading = useId();
  if (links.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <h3 id={heading} className="font-semibold">
        {title}
      </h3>
      <ul aria-labelledby={heading} className="flex flex-wrap gap-2">
        {links.map(({ box, text }) => (
          <li key={box} className="max-w-full">
            <button
              type="button"
              className={cn(buttonStyles({ variant: "secondary" }), "max-w-full text-left font-medium")}
              onClick={() => {
                onGo(box);
              }}
            >
              {icon}
              <span className="min-w-0 break-words">{text}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
