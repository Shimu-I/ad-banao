import { type ReactNode, useState } from "react";

import { controlStyles, Field } from "./Field";

/** The kinds of picture the API accepts. */
const KINDS = "image/jpeg,image/png,image/webp";

/** Props of {@link PictureInput}. */
export interface PictureInputProps {
  label: ReactNode;
  hint?: ReactNode;
  /** The address of the picture saved now; null when there is none. */
  saved: string | null;
  /** Called with the chosen file, or null when the choice was taken back. */
  onPick: (file: File | null) => void;
  "data-testid"?: string;
}

/** Chooses a picture and shows it, or the one that is saved now. */
export function PictureInput({ label, hint, saved, onPick, "data-testid": testId }: PictureInputProps) {
  const [chosen, setChosen] = useState<string | null>(null);
  const shown = chosen ?? saved;
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <div className="flex items-center gap-3">
          {shown ? (
            <img
              src={shown}
              alt=""
              className="size-20 shrink-0 rounded-control border border-line bg-field object-contain"
              onLoad={() => {
                if (chosen) URL.revokeObjectURL(chosen); // it is drawn, so the browser may forget the file
              }}
            />
          ) : null}
          <input
            {...control}
            type="file"
            accept={KINDS}
            data-testid={testId}
            className={`${controlStyles} min-w-0 cursor-pointer file:mr-3 file:cursor-pointer file:font-semibold file:text-outline`}
            onChange={(event) => {
              const file = event.target.files?.[0] ?? null;
              setChosen(file && URL.createObjectURL(file));
              onPick(file);
            }}
          />
        </div>
      )}
    </Field>
  );
}
