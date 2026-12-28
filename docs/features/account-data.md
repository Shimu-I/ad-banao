# Your data and account: backup, restore, delete

On **Profile → Your data and account** a person can export a copy of their work, import a backup, or delete their
account. Added in #187 (export, delete), #189 (import) and #190 (tile layout). Task P4-12.

## What each option does

| Option | Result |
| --- | --- |
| **Export data** | Downloads `adbanao-backup-YYYY-MM-DD.zip`: `adbanao-backup.json` (brands, products, ads), `README.txt` and every picture under `files/` with its original name |
| **Import data** | Reads such a ZIP and **adds** its brands, products and ads to this account. Nothing existing is changed or removed. Ads come back as **drafts** and must be checked again |
| **Delete my account** | Needs the password and a tick box, offers the backup first. Removes the account and everything made with it, and ends the session |

## Stack

| Part | What is used | Where |
| --- | --- | --- |
| Routes | `GET /users/me/export`, `POST /users/me/import` (multipart ZIP), `POST /users/me/delete` | `backend/app/api/v1/account.py` |
| Logic | `build_backup`, `restore_backup`, `delete_account` | `backend/app/services/account_data.py` |
| Web | `AccountData.tsx` (three tiles and the delete dialog) | `web/src/features/profile/components/AccountData.tsx` |
| Activity log | `backup_downloaded`, `backup_restored`, `account_deleted` (the log keeps no name or address of a deleted person) | `backend/app/domain/events.py` |

## Decisions

- **The backup is an ordinary ZIP with JSON and the original files**, so a person can keep it, open it, or use it in
  another tool; it is not tied to AdBanao's database.
- **Import never overwrites.** Merging is the safest choice for a person who already has work; ids are renumbered on the
  way in and the `product_id` inside each ad's scene is remapped.
- **Import treats the file as untrusted.** Limits: ZIP 60 MB, 1000 entries, 15 MB per entry, 150 MB in total, the JSON
  5 MB. Only `adbanao-backup.json` and `files/<key>` with a valid key are read (no paths from the ZIP are used). A
  picture is kept only if its SHA-256 equals its file name **and** Pillow confirms it is a real image of that type;
  otherwise it is left out. Text fields are cut to their column sizes and numbers are validated.
- **Restored ads are drafts**, because an approval belongs to one ad version and the checks must run again
  ([ADR 0011](../adr/0011-immutable-ad-versions.md)). Only the current version is in a backup, not the history.
- **Delete removes data in dependency order** (checks, ads, products, brands, notices, problem reports, codes,
  sessions), blanks the person in the audit log and deletes a stored picture only when no other row uses it. The only
  active admin cannot delete themselves (409), so the site is never left without an admin.
- **A wrong password answers 400** and nothing is deleted.

## Tests

`test_admin_api.py`: a backup contains the expected files; restoring into a second account gives the same pictures and
draft ads; refused inputs (not a ZIP, wrong format, a picture whose bytes do not match its name); a sign-out is
required; delete removes everything but keeps pictures another account still uses; the last admin is protected.
`AccountData.test.tsx` covers the dialog and the import note.
