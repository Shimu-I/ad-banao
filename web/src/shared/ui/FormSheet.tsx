import { type ReactNode, type SubmitEvent, useId } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "./Button";
import { Notice } from "./Notice";
import { Sheet } from "./Sheet";

/** Props of {@link FormSheet}. */
export interface FormSheetProps {
  title: ReactNode;
  /** One or two sentences under the title. */
  description?: ReactNode;
  /** Checks and sends the form. */
  onSubmit: (event: SubmitEvent<HTMLFormElement>) => void;
  onClose: () => void;
  /** The form is being sent. */
  saving: boolean;
  /** Why the form was refused, when no single field is to blame; empty when it was not. */
  problem: string;
  /** The fields. */
  children: ReactNode;
}

/** A form in a panel at the side. A click beside it does not close it, so nothing typed is lost by accident. */
export function FormSheet({ title, description, onSubmit, onClose, saving, problem, children }: FormSheetProps) {
  const { t } = useTranslation();
  const id = useId();
  return (
    <Sheet
      open
      holdsInput
      onClose={onClose}
      title={title}
      description={description}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} data-testid="form-cancel">
            {t("ui.cancel")}
          </Button>
          <Button type="submit" form={id} loading={saving} data-testid="form-save">
            {t("ui.save")}
          </Button>
        </>
      }
    >
      <form id={id} noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
        {children}
        <Notice tone="error" data-testid="form-problem">
          {problem}
        </Notice>
      </form>
    </Sheet>
  );
}
