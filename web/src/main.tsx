import { RouterProvider } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "@/shared/i18n";
import "./styles.css";
import { installNavigation } from "@/app/navigation";
import { AppProviders } from "@/app/providers";
import { router } from "@/app/router";
import { installTaps } from "@/app/taps";
import { installSessionWatch } from "@/features/auth";
import { installCsrf } from "@/shared/api/csrf";

installCsrf(); // every request that changes something sends the CSRF token (P2-12)
// When a session ends, the guard of the open page runs again: a page that needs one makes way for the sign-in page.
installSessionWatch(() => void router.invalidate());
installNavigation(router);
installTaps();

const container = document.getElementById("root");
if (!container) throw new Error("index.html has no #root element");

createRoot(container).render(
  <StrictMode>
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>
  </StrictMode>,
);
