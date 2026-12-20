import type { ReactElement } from "react";
import { createRootRoute, createRoute, createRouter, Outlet } from "@tanstack/react-router";

import { LegacyHome } from "@/legacy/LegacyHome";
import { Admin } from "@/pages/Admin";
import { AdminLogin } from "@/pages/AdminLogin";
import { Create } from "@/pages/Create";
import { Dashboard } from "@/pages/Dashboard";
import { Home } from "@/pages/Home";
import { HeroPreview } from "@/pages/hero-new/HeroNew";
import { ForgotPassword, ResetPassword } from "@/pages/PasswordReset";
import { Privacy } from "@/pages/Privacy";
import { Terms } from "@/pages/Terms";
import { Profile } from "@/pages/Profile";
import { LegacyAdmin, LegacyAdminLogin, LegacyCreate, LegacyDashboard, LegacyProfile } from "@/legacy/pages";

function NotFound() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-24 text-center">
      <h1 className="text-4xl font-semibold">404</h1>
      <p className="mt-3 text-fg-soft">This page does not exist.</p>
      <a href="/next/" className="mt-6 inline-block font-sans font-semibold text-outline underline">
        AdBanao
      </a>
    </main>
  );
}

const rootRoute = createRootRoute({ component: Outlet, notFoundComponent: NotFound });
const homeRoute = createRoute({ getParentRoute: () => rootRoute, path: "/", component: Home });

const page = (path: string, component: () => ReactElement) =>
  createRoute({ getParentRoute: () => rootRoute, path, component });

const routeTree = rootRoute.addChildren([
  homeRoute,
  page("/legacy/home", LegacyHome),
  page("/hero-preview", HeroPreview), // the new hero on its own
  page("/classic-hero", () => <Home hero="classic" />), // the whole Home page with the original hero, kept safe
  page("/privacy", Privacy),
  page("/terms", Terms),
  page("/forgot", ForgotPassword),
  page("/reset", ResetPassword),
  page("/profile", Profile),
  page("/legacy/profile", LegacyProfile),
  page("/dashboard", Dashboard),
  page("/legacy/dashboard", LegacyDashboard),
  page("/create", Create),
  page("/legacy/create", LegacyCreate),
  page("/admin-login", AdminLogin),
  page("/legacy/admin-login", LegacyAdminLogin), // the old copy, kept only so scripts/visual_pages.py can compare it with the React page
  page("/admin", Admin),
  page("/legacy/admin", LegacyAdmin),
]);

export const router = createRouter({ routeTree, basepath: "/next" });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
