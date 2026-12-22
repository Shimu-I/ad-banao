# Report a problem

A round flag button at the bottom right of the ad maker (deep green) lets a signed-in person tell the admins about a
problem. Admins answer from a Reports page and the answer reaches the person under their bell. Added in #185; button
moved to the right and recoloured in #190. Task P4-12.

## Flow

1. The person clicks the flag, writes what went wrong (at least 5 characters) and sends it. The current page is saved
   with the report.
2. Every admin gets a "problem report" notice in their bell.
3. In **Admin → Reports** the admin sees open and resolved reports, writes an optional reply and marks it resolved.
4. A reply becomes a notice for the person who reported.

## Stack

| Part | What is used | Where |
| --- | --- | --- |
| Table | `issue_reports` (`user_id` set null on delete, `message`, `page`, `status` open/resolved, `reply`, `created_at`, `resolved_at`), migration `0013` | `backend/app/db/models.py` |
| Routes | `POST /reports` (limit 10 a day per person); admin: `GET /admin/reports?status=open|resolved|all`, `POST /admin/reports/{id}/resolve` | `backend/app/api/v1/reports.py`, `admin.py` |
| Activity log | `issue_reported`, `admin_resolved_report` | `backend/app/domain/events.py` |
| Web | `ReportIssue.tsx` (button and form), `AdminReports.tsx` (page) | `web/src/components/`, `web/src/pages/` |

## Decisions

- **Why a database table and a notice, not only email.** Reports must work when mail is not set up and must be answered
  in the same place; email stays optional.
- **The report survives account deletion** (`user_id` is set to null), so the admin's history is not lost; deleting an
  account removes the person's own reports ([account-data.md](account-data.md)).
- **Limit of 10 a day** stops a script from filling the table.
- **The button is hidden in the pixel comparison** with the old pages, because the old pages never had it.

## Tests

`ReportIssue.test.tsx`, `AdminReports.test.tsx`, and the API cases for sending, the daily limit, admin listing,
resolving with a reply and the notice to the reporter (`test_admin_api.py`).
