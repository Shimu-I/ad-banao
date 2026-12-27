import { useId, type KeyboardEvent, type ReactNode } from "react";

import { cn } from "@/shared/lib/utils";

/** One tab: its button and what it shows. */
export interface Tab<Id extends string> {
  id: Id;
  label: ReactNode;
  content: ReactNode;
}

/** Props of {@link Tabs}. */
export interface TabsProps<Id extends string> {
  /** What the tabs choose between, for screen readers. */
  label: string;
  tabs: readonly Tab<Id>[];
  /** The id of the open tab. */
  value: Id;
  onChange: (id: Id) => void;
}

/** The place in the row that a key moves to, or null when the key is not one of ours. */
function target(key: string, index: number, count: number): number | null {
  switch (key) {
    case "ArrowRight":
      return (index + 1) % count;
    case "ArrowLeft":
      return (index - 1 + count) % count;
    case "Home":
      return 0;
    case "End":
      return count - 1;
    default:
      return null;
  }
}

/** Tabs over one panel. Tab reaches the open tab; the arrow keys, Home and End open the others. */
export function Tabs<Id extends string>({ label, tabs, value, onChange }: TabsProps<Id>) {
  const base = useId();
  const open = tabs.find((tab) => tab.id === value);

  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const next = target(event.key, index, tabs.length);
    if (next === null) return;
    event.preventDefault(); // Home and End would scroll the page
    onChange(tabs[next].id);
    document.getElementById(`${base}-tab-${tabs[next].id}`)?.focus();
  };

  return (
    <div className="font-sans">
      <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
        {tabs.map((tab, index) => {
          const selected = tab.id === value;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              id={`${base}-tab-${tab.id}`}
              aria-selected={selected}
              aria-controls={selected ? `${base}-panel` : undefined}
              tabIndex={selected ? 0 : -1}
              onClick={() => {
                onChange(tab.id);
              }}
              onKeyDown={(event) => {
                onKeyDown(event, index);
              }}
              className={cn(
                "min-h-touch shrink-0 cursor-pointer border-b-2 border-transparent px-4 text-body font-medium text-fg-soft",
                "hover:text-fg focus-visible:outline-3 focus-visible:-outline-offset-3 focus-visible:outline-focus",
                selected && "border-outline text-outline",
              )}
            >
              {tab.label}
            </button>
          );
        })}
      </div>
      {open ? (
        <div
          key={open.id}
          role="tabpanel"
          id={`${base}-panel`}
          aria-labelledby={`${base}-tab-${open.id}`}
          className="pt-4"
        >
          {open.content}
        </div>
      ) : null}
    </div>
  );
}
