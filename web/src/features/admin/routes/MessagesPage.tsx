import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, EmptyState, Input, Notice, Textarea, useToast } from "@/shared/ui";

import { UnknownEmailError, useSendMessage, useSentMessages } from "../api";
import { AdminPage } from "../components/AdminPage";
import { Card } from "../components/Card";
import { Loaded } from "../components/Loaded";
import { MoreButton } from "../components/MoreButton";
import { useFormat } from "../format";
import { type MessageForm, messageSchema } from "../schemas";

const EMPTY: MessageForm = { audience: "everyone", email: "", title: "", body: "" };

/** Messages at /next/admin/notifications: write to one user or everyone, and see what was sent. */
export function MessagesPage() {
  const { t } = useTranslation();
  const { ago } = useFormat();
  const sent = useSentMessages();
  return (
    <AdminPage title={t("admin.messages")}>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Card title={t("admin.message.title")} lede={t("admin.message.text")}>
          <Compose />
        </Card>
        <Card title={t("admin.message.recent")}>
          <Loaded query={sent}>
            {({ pages }) =>
              pages[0].items.length ? (
                <ul className="flex flex-col divide-y divide-line">
                  {pages.flatMap(({ items }, page) =>
                    items.map(({ at, detail }, index) => (
                      <li key={`${String(page)}-${String(index)}`} className="flex justify-between gap-4 py-2">
                        <span className="min-w-0 wrap-anywhere">{detail}</span>
                        <span className="shrink-0 text-caption text-fg-soft">{ago(at)}</span>
                      </li>
                    )),
                  )}
                </ul>
              ) : (
                <EmptyState title={t("admin.message.none")} description={t("admin.message.noneText")} />
              )
            }
          </Loaded>
          <MoreButton list={sent} />
        </Card>
      </div>
    </AdminPage>
  );
}

function Compose() {
  const { t } = useTranslation();
  const { count } = useFormat();
  const toast = useToast();
  const errorText = useErrorText();
  const send = useSendMessage();
  const { register, handleSubmit, reset, setError, control, formState } = useForm({
    resolver: zodResolver(messageSchema),
    defaultValues: EMPTY,
  });
  const audience = useWatch({ control, name: "audience" });
  const { email, title, body } = formState.errors;
  const submit = handleSubmit((values) => {
    send.mutate(values, {
      onSuccess: (answer) => {
        reset();
        toast(t("admin.message.sent", { n: count(answer.sent) }), "success");
      },
      onError: (error) => {
        if (error instanceof UnknownEmailError)
          setError("email", { message: "admin.message.noUser" }, { shouldFocus: true });
      },
    });
  });
  return (
    <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
      <fieldset>
        <legend className="font-medium">{t("admin.message.to")}</legend>
        <div className="flex flex-wrap gap-x-6">
          {(["everyone", "one"] as const).map((value) => (
            <label key={value} className="flex min-h-touch cursor-pointer items-center gap-2">
              <input
                type="radio"
                value={value}
                className="size-5 accent-brand"
                data-testid={`message-${value}`}
                {...register("audience")}
              />
              {t(`admin.message.${value}`)}
            </label>
          ))}
        </div>
      </fieldset>
      {audience === "one" ? (
        <Input
          type="email"
          label={t("admin.message.email")}
          error={email?.message && t(email.message)}
          data-testid="message-email"
          {...register("email")}
        />
      ) : null}
      <Input
        label={t("admin.message.subject")}
        error={title?.message && t(title.message)}
        data-testid="message-title"
        {...register("title")}
      />
      <Textarea
        label={t("admin.message.body")}
        error={body?.message && t(body.message)}
        data-testid="message-body"
        {...register("body")}
      />
      <Notice tone="error">{send.error instanceof UnknownEmailError ? "" : errorText(send.error)}</Notice>
      <Button type="submit" className="self-start" loading={send.isPending} data-testid="message-send">
        {t("admin.message.send")}
      </Button>
    </form>
  );
}
