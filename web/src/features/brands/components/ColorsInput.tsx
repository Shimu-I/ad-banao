import { Plus, X } from "lucide-react";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/shared/ui";

/** Props of {@link ColorsInput}. */
export interface ColorsInputProps {
  label: string;
  /** The words on the button, which name the list they add to. */
  addLabel: string;
  /** The colours, as #RRGGBB in capitals. */
  value: string[];
  /** Whether one more colour can be added. */
  room: boolean;
  onChange: (colors: string[]) => void;
}

/** A short list of colours: pick one, add it, take one away. */
export function ColorsInput({ label, addLabel, value, room, onChange }: ColorsInputProps) {
  const { t } = useTranslation();
  const id = useId();
  const [next, setNext] = useState("#1B4D34");
  return (
    <div role="group" aria-labelledby={id} className="flex flex-col gap-2">
      <p id={id} className="font-medium">
        {label}
      </p>
      {value.length ? (
        <ul className="flex flex-wrap gap-2">
          {value.map((color) => (
            <li key={color}>
              <Button
                variant="secondary"
                aria-label={t("brands.removeColor", { color })}
                onClick={() => {
                  onChange(value.filter((other) => other !== color));
                }}
              >
                <span
                  aria-hidden="true"
                  className="size-5 rounded-full border border-control"
                  style={{ background: color }}
                />
                {color}
                <X aria-hidden="true" className="size-4" />
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      {room ? (
        <div className="flex items-center gap-2">
          <input
            type="color"
            aria-label={t("brands.pickColor")}
            value={next}
            className="size-touch cursor-pointer rounded-control border border-control bg-field p-1 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus"
            onChange={(event) => {
              setNext(event.target.value.toUpperCase());
            }}
          />
          <Button
            variant="ghost"
            onClick={() => {
              if (!value.includes(next)) onChange([...value, next]);
            }}
          >
            <Plus aria-hidden="true" className="size-4" />
            {addLabel}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
