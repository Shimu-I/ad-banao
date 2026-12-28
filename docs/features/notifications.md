# Notifications

A bell in the top bar shows what the person has not read yet. Each notice has an icon, a short preview and opens in full
in an overlay. Admins can send an announcement to one user or to everyone. Added in #183 (bell, admin sending) and #190
(icons, preview, overlay, longer announcements). Task P4-12.

## What the person sees

1. A bell with the number of unread notices, in the top bar of the Dashboard, Create, Profile, Admin and, when signed
   in, the home page.
2. The list: a round icon per kind (megaphone for an announcement, person-plus for a new sign-up, flag for a problem
   report), the title, a preview cut to two lines with an ellipsis, the age ("5 min ago") and a dot while unread.
3. Click a notice: an overlay opens with the whole message, written exactly as the admin typed it (line breaks kept),
   and it is marked read. Escape, the Close button or a click outside closes it.

## Stack

| Part | What is used | Where |
| --- | --- | --- |
| Table | `notifications` (`user_id` cascade, `title` up to 160, `body` text up to 5000, `kind` message/signup/report, `created_at`, `read_at`), migration `0012`, row-level security on PostgreSQL | `backend/app/db/models.py`, `backend/alembic/versions/0012_notifications.py` |
| Service | `notify`, `notify_admins`, `active_user_ids` | `backend/app/services/notifications.py` |
| Routes | `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all` (own notices only); admin: `POST /admin/notifications` (one user or all), `GET /admin/notifications/sent` | `backend/app/api/v1/notifications.py`, `admin.py` |
| Bell | React component, polls every 60 seconds, overlay drawn with a portal | `web/src/features/profile/components/NotificationBell.tsx` |
| Admin page | Write and send, and the list of what was sent | `web/src/features/admin/routes/MessagesPage.tsx` |
| Activity log | Event `admin_notified` | `backend/app/domain/events.py` |

## Decisions

- **Plain text, not HTML.** Titles and messages are shown as text, so an announcement cannot inject markup. Line breaks
  are kept with CSS.
- **Polling, not push.** A request every minute is enough for announcements and needs no extra service on a free host.
- **Preview in CSS (`line-clamp`)** instead of cutting the text in code, so the cut follows the width of the screen.
- **Admins are told too.** A new sign-up and each problem report add a notice for every admin, so the bell replaces
  checking the console.
- **Sending twice is possible.** An announcement to everyone creates one row per active user; the sent list shows how
  many people it reached.

## Tests

Bell: counts, mark read, mark all read, Bangla, the full overlay (`NotificationBell.test.tsx`). Admin page:
`features/admin/log.test.tsx`. API: sending to one and to all, reading only your own, admin only
(`backend/tests/integration/test_admin_api.py`). The home-page bell is checked in `Home.test.tsx`.
