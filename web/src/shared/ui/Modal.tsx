import { X } from "lucide-react";
import { useId, useLayoutEffect, useRef, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cn } from "@/shared/lib/utils";

import { IconButton } from "./IconButton";

/** Props of `Dialog` and `Sheet`. */
export interface ModalProps {
  /** Whether it is shown. Its content is thrown away when it closes, so a form inside starts empty next time. */
  open: boolean;
  /** Called when the person closes it: the close button, Escape or a click outside. Set `open` to false here. */
  onClose: () => void;
  /** It holds something typed, so a click outside does not close it. */
  holdsInput?: boolean;
  /** The heading, which is also its name for screen readers. */
  title: ReactNode;
  /** One or two sentences under the heading. */
  description?: ReactNode;
  children?: ReactNode;
  /** The buttons at the bottom, the main one last. */
  footer?: ReactNode;
  "data-testid"?: string;
}

/**
 * The shared part of `Dialog` and `Sheet`: a native modal `<dialog>`. The browser keeps the focus inside, makes the
 * page behind it inert, closes it on Escape and gives the focus back afterwards.
 */
export function Modal({ open, ...rest }: ModalProps & { className: string }) {
  return open ? <OpenModal {...rest} /> : null;
}

function OpenModal({
  onClose,
  holdsInput = false,
  title,
  description,
  children,
  footer,
  className,
  "data-testid": testId,
}: Omit<ModalProps, "open"> & { className: string }) {
  const { t } = useTranslation();
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();

  // A layout effect, because its clean-up runs while the element is still in the page: only then does close() give the
  // focus back to the button that opened it.
  useLayoutEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);

  return (
    <dialog
      ref={ref}
      data-testid={testId}
      closedby={holdsInput ? "closerequest" : "any"}
      aria-labelledby={`${id}-title`}
      aria-describedby={description ? `${id}-description` : undefined}
      onClose={(event) => {
        // The event comes late: React's strict mode has opened the dialog again by then. A `close` of something inside
        // is not ours either.
        if (event.target === event.currentTarget && !event.currentTarget.open) onClose();
      }}
      className={cn(
        "flex flex-col overflow-hidden border border-line bg-surface p-0 font-sans text-fg shadow-raised backdrop:bg-black/50",
        className,
      )}
    >
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="flex flex-col gap-2 p-5 pr-16">
          <h2 id={`${id}-title`} className="text-heading font-semibold">
            {title}
          </h2>
          {description ? (
            <p id={`${id}-description`} className="text-body text-fg-soft">
              {description}
            </p>
          ) : null}
        </div>
        {children ? <div className="min-h-0 overflow-y-auto px-5 pt-1 pb-5">{children}</div> : null}
        {footer ? <div className="flex flex-wrap justify-end gap-3 border-t border-line p-5">{footer}</div> : null}
        {/* Last in the page order, so the focus starts in the content and not on the way out. */}
        <IconButton
          label={t("ui.close")}
          icon={X}
          className="absolute top-3 right-3"
          onClick={() => {
            ref.current?.close();
          }}
        />
      </div>
    </dialog>
  );
}
