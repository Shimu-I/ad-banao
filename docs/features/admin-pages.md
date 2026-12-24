# Admin console as separate pages

The admin console is one React page with a left menu; each menu item now shows its own page. Added in #182, with
Notifications in #183 and Reports in #185. Task P4-12.

| Menu item | Shows |
| --- | --- |
| Dashboard | Overview counts and the latest activity |
| Users | Search, suspend and reactivate, make or remove admin, sign out everywhere, CSV export |
| Activity | Who did what, with filters and CSV export |
| Analytics | Returning users, activity levels, ads per day, feature use, busiest hours, top creators |
| Notifications | Send an announcement; list of what was sent ([notifications.md](notifications.md)) |
| Reports | Problem reports and replies ([report-a-problem.md](report-a-problem.md)) |

## Decisions

- **One component, address hash per page** (`#dashboard`, `#users`, `#activity`, `#analytics`, `#notifications`,
  `#reports`). The sections stay mounted and are hidden, so nothing reloads when switching, the browser's back button
  works, and the Selenium page objects only needed a `go_users()` step.
- **Admin sign-in is separate** from the user sign-in and needs a secret word ([10-security-and-privacy.md](../10-security-and-privacy.md#admin-access)).
- **All text in English and Bangla** (`web/src/pages/adminCopy.ts`; a test keeps the keys equal).
