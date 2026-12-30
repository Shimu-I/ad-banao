import { useTranslation } from "react-i18next";

import { Button } from "@/shared/ui";

/** Loads the next part of a list; it is not there after the last one. */
export function MoreButton({
  list,
}: {
  list: { hasNextPage: boolean; isFetchingNextPage: boolean; fetchNextPage: () => unknown };
}) {
  const { t } = useTranslation();
  return list.hasNextPage ? (
    <Button
      variant="secondary"
      className="self-center"
      loading={list.isFetchingNextPage}
      onClick={() => void list.fetchNextPage()}
    >
      {t("admin.more")}
    </Button>
  ) : null;
}
