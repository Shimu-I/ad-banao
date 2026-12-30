import { Modal, type ModalProps } from "./Modal";

/** A panel for longer content, such as settings or a menu: from the bottom on phones, at the right on wider screens. */
export function Sheet(props: ModalProps) {
  return (
    <Modal
      {...props}
      className="mx-0 mt-auto mb-0 max-h-[85dvh] w-full max-w-none rounded-t-card pb-[env(safe-area-inset-bottom,0px)] sm:my-0 sm:mr-0 sm:ml-auto sm:h-dvh sm:max-h-dvh sm:max-w-md sm:rounded-none"
    />
  );
}
