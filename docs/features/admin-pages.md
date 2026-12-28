# Admin console

The pages where admins see how the app is used and look after accounts. Code: `web/src/features/admin/`. Rebuilt in P4-10.

| Page | Address under `/next` | Shows |
| --- | --- | --- |
| Overview | `/admin` | Counts against the period before, sign-ups and active users per day, top users |
| Users | `/admin/users` | Search, filters, order, CSV export |
| One user | `/admin/users/<id>` | Account, what they made, recent activity; suspend and reactivate, make or remove admin, sign out everywhere |
| Activity log | `/admin/activity` | Who did what, by period and kind, CSV export |
| Analytics | `/admin/analytics` | Ads per day, busiest hours, activity levels, feature use, top creators |
| Notifications | `/admin/notifications` | Send a message to everyone or one person; list of what was sent ([notifications.md](notifications.md)) |
| Reports | `/admin/reports` | Problem reports and replies ([report-a-problem.md](report-a-problem.md)) |

## Decisions

- **Every page has its own address, and so do its filters** (`?q=`, `?status=`, `?period=`, `?page=`). Back, reload and a copied link
  show the same rows, and the way back from a user leads to the same list.
- **Only a session made on the admin sign-in page opens the console.** It needs a secret word
  ([10-security-and-privacy.md](../10-security-and-privacy.md#admin-access)). The page asks `GET /admin/session` before it loads; anyone
  else is sent to the admin sign-in page. The API checks every request again.
- **Every change to an account asks first**, and the server decides about the last admin.
- **A chart has a table.** "Show as a table" lists every number that the columns show.
- **All text in English and Bangla**, under `admin.` in `web/src/shared/i18n/locales/`.

## Tests

`web/src/features/admin/*.test.ts(x)`, `web/src/app/guards.test.tsx` (who gets in), `tests/e2e/test_admin.py`, `tests/e2e/test_i18n.py`,
`backend/tests/integration/test_admin_api.py`.
