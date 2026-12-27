import { useNavigate, useSearch } from "@tanstack/react-router";
import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

import { useToast } from "@/shared/ui";

/** Says that the address is confirmed when the emailed link brought the person here (`?verified=1`). */
export function VerifiedNotice() {
  const { t } = useTranslation();
  const toast = useToast();
  const navigate = useNavigate();
  const verified = "verified" in useSearch({ strict: false });
  const told = useRef(false);
  useEffect(() => {
    if (!verified || told.current) return;
    told.current = true;
    toast(t("auth.verify.done"), "success");
    void navigate({ to: ".", search: {}, replace: true, viewTransition: false }); // so a reload does not say it again
  }, [navigate, t, toast, verified]);
  return null;
}
