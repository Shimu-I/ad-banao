import { Flag } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { serverMessage } from "@/shared/api/apiError";
import { API_BASE, apiFetch } from "@/shared/api/client";
import { Button, Dialog, Notice, Textarea } from "@/shared/ui";

/** The fewest letters the API takes. */
const SHORTEST = 5;

/**
 * The round "report a problem" button in the corner of the ad maker, and the small form it opens. The report goes to the
 * admins: they see it under their bell and on the Reports page.
 */
export function ReportIssue() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const close = () => {
    setOpen(false);
    setDone(false);
    setError("");
  };

  const send = async () => {
    const message = text.trim();
    if (message.length < SHORTEST) {
      setError(t("report.short"));
      return;
    }
    setBusy(true);
    setError("");
    try {
      const answer = await apiFetch(`${API_BASE}/reports`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, page: "create" }),
      });
      if (answer.ok) {
        setText("");
        setDone(true);
      } else setError(await serverMessage(answer, t("report.fail")));
    } catch {
      setError(t("report.fail"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button
        type="button"
        data-testid="report-open"
        aria-label={t("report.title")}
        title={t("report.title")}
        className="fixed right-4 bottom-4 z-50 flex size-12 items-center justify-center rounded-full bg-brand text-on-brand shadow-raised hover:bg-brand-strong"
        onClick={() => {
          setOpen(true);
        }}
      >
        <Flag aria-hidden="true" className="size-5" />
      </button>
      <Dialog
        open={open}
        holdsInput
        onClose={close}
        title={t("report.title")}
        description={done ? undefined : t("report.help")}
        footer={
          <>
            <Button variant="secondary" onClick={close}>
              {t("ui.close")}
            </Button>
            {done ? null : (
              <Button loading={busy} onClick={() => void send()} data-testid="report-send">
                {t("report.send")}
              </Button>
            )}
          </>
        }
      >
        {done ? (
          <Notice tone="info" data-testid="report-thanks">
            {t("report.thanks")}
          </Notice>
        ) : (
          <div className="flex flex-col gap-3">
            <Textarea
              label={t("report.place")}
              maxLength={2000}
              value={text}
              data-testid="report-text"
              onChange={(event) => {
                setText(event.target.value);
              }}
            />
            <Notice tone="error" data-testid="report-error">
              {error}
            </Notice>
          </div>
        )}
      </Dialog>
    </>
  );
}
