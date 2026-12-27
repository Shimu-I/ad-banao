import { Modal, type ModalProps } from "./Modal";

/** A question or a short form in the middle of the screen, over a page that waits for it. */
export function Dialog(props: ModalProps) {
  return <Modal {...props} className="m-auto max-h-[85dvh] w-[min(32rem,calc(100vw-2rem))] rounded-card" />;
}
