import { CircleAlert, CircleCheck, Info, X } from "lucide-react";
import { createContext, use, useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

import { IconButton } from "./IconButton";

/** How long a message stays when nobody points at it. */
export const TOAST_MS = 6000;

const TONES = {
  success: { icon: CircleCheck, className: "bg-success-bg text-success-fg" },
  info: { icon: Info, className: "bg-surface text-fg" },
  error: { icon: CircleAlert, className: "bg-error-bg text-error-fg" },
};

/** What a message is about; it picks the colour and the icon. */
export type ToastTone = keyof typeof TONES;

type ShowToast = (message: string, tone?: ToastTone) => void;

interface ToastEntry {
  id: number;
  message: string;
  tone: ToastTone;
}

const ToastContext = createContext<ShowToast | null>(null);

/**
 * The function that shows a short message at the bottom of the screen: `toast(t("saved"), "success")`. An error stays
 * until it is closed. A failure inside an open dialog belongs in the dialog, which covers the messages.
 */
export function useToast(): ShowToast {
  const show = use(ToastContext);
  if (!show) throw new Error("useToast needs a <ToastProvider> above it");
  return show;
}

/** Holds the messages of {@link useToast} and shows them over the page. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastEntry[]>([]);
  const nextId = useRef(0);

  const show = useCallback<ShowToast>((message, tone = "info") => {
    nextId.current += 1;
    const id = nextId.current;
    setToasts((current) => [...current, { id, message, tone }]);
  }, []);
  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  return (
    <ToastContext value={show}>
      {children}
      {/* Always in the page: screen readers only announce changes in a live region they already know. */}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-4 bottom-[calc(1rem+env(safe-area-inset-bottom,0px))] z-50 flex flex-col items-center gap-2 sm:items-end"
      >
        {toasts.map((toast) => (
          <ToastCard key={toast.id} {...toast} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext>
  );
}

function ToastCard({ id, message, tone, onDismiss }: ToastEntry & { onDismiss: (id: number) => void }) {
  const { t } = useTranslation();
  const [held, setHeld] = useState(false);
  const { icon: Icon, className } = TONES[tone];

  useEffect(() => {
    if (held || tone === "error") return;
    const timer = setTimeout(() => {
      onDismiss(id);
    }, TOAST_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [held, id, onDismiss, tone]);

  return (
    <div
      role={tone === "error" ? "alert" : undefined}
      onPointerEnter={() => {
        setHeld(true);
      }}
      onPointerLeave={() => {
        setHeld(false);
      }}
      className={cn(
        "pointer-events-auto flex w-full max-w-sm items-center gap-3 rounded-card border border-line py-1 pr-1 pl-4",
        "font-sans text-body shadow-raised",
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-5 shrink-0" />
      <p className="min-w-0 flex-1 py-2 break-words">{message}</p>
      <IconButton
        label={t("ui.dismiss")}
        icon={X}
        className="text-current hover:bg-black/10"
        onFocus={() => {
          setHeld(true);
        }}
        onBlur={() => {
          setHeld(false);
        }}
        onClick={() => {
          onDismiss(id);
        }}
      />
    </div>
  );
}
