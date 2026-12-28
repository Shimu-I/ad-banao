import { useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { useTranslation } from "react-i18next";

import type { Session } from "../session";

/** A box of typed chips (features, allowed claims): Enter or a comma adds one, Backspace on an empty box removes one. */
export function Chips({
  ed,
  list,
  id,
  inputId,
  label,
}: {
  ed: Session;
  list: "feat" | "claims";
  id: string;
  inputId: string;
  label: string;
}) {
  const { t } = useTranslation();
  const [value, setValue] = useState("");
  const items = ed.s[list];
  const key = (e: ReactKeyboardEvent<HTMLInputElement>) => {
    if ((e.key === "Enter" || e.key === ",") && value.trim()) {
      e.preventDefault();
      if (ed.addChip(list, value.trim())) setValue("");
    } else if (e.key === "Backspace" && !value && items.length) {
      ed.removeChip(list, items.length - 1);
    }
  };
  return (
    <div id={id} className="inp chips">
      {items.map((text, i) => (
        <span className="chip" key={`${String(i)}:${text}`}>
          {text}
          <button
            type="button"
            data-i={i}
            aria-label={t("editor.chip.remove", { text })}
            onClick={() => {
              ed.removeChip(list, i);
              document.getElementById(inputId)?.focus();
            }}
          >
            ×
          </button>
        </span>
      ))}
      <input
        id={inputId}
        aria-label={label}
        placeholder={t("editor.chip.type")}
        value={value}
        onChange={(e) => {
          setValue(e.target.value);
        }}
        onKeyDown={key}
      />
    </div>
  );
}
