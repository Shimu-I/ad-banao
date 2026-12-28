import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { meQuery } from "@/features/auth";
import { usePageTitle } from "@/shared/lib/usePageTitle";
import { ErrorState, Skeleton, SkeletonGroup } from "@/shared/ui";

import { AccountData } from "../components/AccountData";
import { DetailsForm } from "../components/DetailsForm";
import { PasswordForm } from "../components/PasswordForm";
import { PhotoEditor } from "../components/PhotoEditor";

/** The account page at /profile: photo, details, password, and the person's own data. */
export function Profile() {
  const { t } = useTranslation();
  usePageTitle(t("profile.pageTitle"));
  const { data: user, dataUpdatedAt, error, isFetching, refetch } = useQuery(meQuery);

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-6">
      {user ? (
        <>
          <section className="flex flex-col items-center gap-5 rounded-card border border-line bg-success-bg p-6 text-center sm:flex-row sm:text-left">
            <PhotoEditor user={user} photoVersion={dataUpdatedAt} />
            <div className="flex min-w-0 flex-col gap-2">
              <h1 className="text-title font-semibold">{t("profile.title")}</h1>
              <p className="wrap-anywhere">{t("profile.signedInAs", { email: user.email })}</p>
              <p className="flex flex-wrap justify-center gap-2 text-caption font-semibold sm:justify-start">
                <span className="rounded-full bg-surface px-3 py-1">{t("profile.free")}</span>
                {user.role === "admin" ? (
                  <span className="rounded-full bg-warning-bg px-3 py-1 text-warning-fg">{t("home.admin")}</span>
                ) : null}
              </p>
            </div>
          </section>
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <DetailsForm user={user} />
            <PasswordForm />
            <AccountData />
          </div>
        </>
      ) : (
        <>
          <h1 className="text-title font-semibold">{t("profile.title")}</h1>
          {error ? (
            <ErrorState error={error} onRetry={() => void refetch()} retrying={isFetching} />
          ) : (
            <SkeletonGroup className="grid gap-6 lg:grid-cols-2">
              <Skeleton className="h-96 rounded-card" />
              <Skeleton className="h-96 rounded-card" />
            </SkeletonGroup>
          )}
        </>
      )}
    </main>
  );
}
