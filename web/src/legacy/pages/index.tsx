import { LegacyPage } from "../LegacyPage";

import profileHtml from "./profile.html?raw";
import profileCss from "./profile.css?raw";
import { run as profileRun } from "./profile";
import dashboardHtml from "./dashboard.html?raw";
import dashboardCss from "./dashboard.css?raw";
import { run as dashboardRun } from "./dashboard";
import createHtml from "./create.html?raw";
import createCss from "./create.css?raw";
import { run as createRun } from "./create";
import adminHtml from "./admin.html?raw";
import adminCss from "./admin.css?raw";
import { run as adminRun } from "./admin";
import admin_loginHtml from "./admin-login.html?raw";
import admin_loginCss from "./admin-login.css?raw";
import { run as admin_loginRun } from "./admin-login";

export function LegacyProfile() {
  return (
    <LegacyPage
      name="profile"
      title={"Your profile – AdBanao"}
      html={profileHtml}
      css={profileCss}
      run={profileRun}
      fonts={["https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Source+Serif+4:wght@500;600;700&display=swap"]}
      tailwind
      bodyClass="bg-cream text-ink font-sans antialiased dark:bg-[#0c1511] dark:text-[#e8efe9]"
      htmlAttrs={{"lang": "en"}}
    />
  );
}

export function LegacyDashboard() {
  return (
    <LegacyPage
      name="dashboard"
      title={"Dashboard – AdBanao"}
      html={dashboardHtml}
      css={dashboardCss}
      run={dashboardRun}
      fonts={["https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&family=Hind+Siliguri:wght@400;500;600;700&family=Noto+Serif+Bengali:wght@500;600;700&display=swap"]}
      htmlAttrs={{"lang": "en", "data-theme": "light"}}
    />
  );
}

export function LegacyCreate() {
  return (
    <LegacyPage
      name="create"
      title={"Create an ad – AdBanao"}
      html={createHtml}
      css={createCss}
      run={createRun}
      fonts={["https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Hind+Siliguri:wght@400;500;600;700&family=Source+Serif+4:wght@500;600;700&display=swap"]}
      tailwind
      bodyClass="bg-cream text-ink font-sans antialiased dark:bg-[#0c1511] dark:text-[#e8efe9]"
      bodyStyle="visibility:hidden"
      htmlAttrs={{"lang": "en"}}
    />
  );
}

export function LegacyAdmin() {
  return (
    <LegacyPage
      name="admin"
      title={"AdBanao Admin"}
      html={adminHtml}
      css={adminCss}
      run={adminRun}
      fonts={["https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@500;600;700&family=Hind+Siliguri:wght@400;500;600;700&family=Noto+Serif+Bengali:wght@500;600;700&display=swap"]}
      htmlAttrs={{"lang": "en", "data-theme": "light"}}
    />
  );
}

export function LegacyAdminLogin() {
  return (
    <LegacyPage
      name="admin-login"
      title={"AdBanao – Admin sign in"}
      html={admin_loginHtml}
      css={admin_loginCss}
      run={admin_loginRun}
      fonts={["https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600;700&family=Hind+Siliguri:wght@400;500;600&family=Noto+Serif+Bengali:wght@600;700&display=swap"]}
      htmlAttrs={{"lang": "en", "data-theme": "light"}}
    />
  );
}
