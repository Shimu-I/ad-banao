# Test cases that are not in the catalogue yet (P1-25)

The team approved every row proposed until 2026-12-29 (P8-15, point 1). The 119 rows whose tests were known are in docs/testing/ and their tests carry the IDs.
This file keeps the rest: rows to approve, and approved rows that P8-16 finishes. A row leaves this file when it is in the catalogue.

## To approve: notifications (P4-13) and problem reports (P4-14)

Drafted on 2026-12-29. The tests exist and carry other IDs for now. Asked from the side of a seller: does the message arrive, is my text safe, do I get an answer.

| Proposed ID | Title | Phase | Steps | Expected | Tests waiting |
| --- | --- | --- | --- | --- | --- |
| API-NOTIF-001 | My notifications | P4 | an admin writes to one person; that person reads the list, marks one read, then all | newest first with the unread count; `read` true for the one; unread 0 after all | integration/test_admin_api.py::test_an_admin_message_reaches_one_user_or_everyone_and_the_bell_reads_it |
| API-NOTIF-002 | Nobody reads or marks another person's | P4 | mark another person's notification read; mark all of one's own read | 404; the other person's stay unread | integration/test_account_data.py::test_marking_notifications_read_touches_only_ones_own |
| API-NOTIF-003 | Sending a message | P4 | an admin writes to one person, to everyone, to an unknown person, without a title; a seller tries to | 201 with the number of people; 404; 422; 403 | integration/test_admin_api.py::test_only_admins_send_messages_and_nobody_reads_someone_elses |
| API-NOTIF-004 | Admins hear about a new sign-up | P4 | somebody signs up | each admin has the notification "New sign-up" | integration/test_admin_api.py::test_admins_are_told_about_a_new_sign_up |
| UT-WEB-045 | The bell | P4 | unread messages; open a long one; mark all read; the server does not answer | count and list as plain text; the whole message in an overlay; no count; no error on the page | web/src/features/profile/components/NotificationBell.test.tsx |
| API-REPORT-001 | A report gets an answer | P4 | a seller reports a problem; an admin closes it with an answer | 201; every admin is told; the report is open, then resolved; the answer is in the seller's notifications | integration/test_admin_api.py::test_a_problem_report_reaches_the_admin_who_answers_and_the_person_is_told |
| API-REPORT-002 | Who may report and read reports | P4 | signed out; a message under 5 characters; a seller reads or closes reports; an unknown report | 401; 422; 403; 404 | integration/test_admin_api.py::test_reports_are_for_signed_in_people_and_only_admins_read_them |
| API-REPORT-003 | Reports have a daily limit | P4 | send 11 reports in one day | 10 are saved; the 11th gets 429 | integration/test_account_data.py::test_a_problem_report_reaches_the_admins_and_is_limited_per_day |
| UT-WEB-046 | The report form | P4 | open the form, send without words, send, the server refuses | asks for a few words; thanks and says that the answer comes under the bell; the reason is shown | web/src/features/editor/components/ReportIssue.test.tsx |

## Approved: change of UT-IMG-006, done with its code in P5-18

| ID | Field | Current | Approved | Why |
| --- | --- | --- | --- | --- |
| UT-IMG-006 | Steps | 599 x 800 product; 63 x 63 logo | 319 x 800 product; 599 x 800 product; 63 x 63 logo | |
| UT-IMG-006 | Expected | rejected; logo min 64 | 319 px: rejected, code too_small (hard minimum MIN_SIDE_PRODUCT_HARD = 320 on the short side); 599 px: accepted with warning low_resolution (recommended 600); logo below 64: rejected | Sellers reuse WhatsApp/Facebook-compressed photos and screenshot crops; the Facebook photo box is about 528 x 630, so 320-599 px still prints acceptably, while below 320 the ad is unusable. Matches the readiness rule "warn unless it makes the ad wrong". Approved in direction by the project owner 2026-12-18 |

The product upload passes `reject_below=MIN_SIDE_PRODUCT_HARD` (320). integration/test_profiles_api.py::test_small_product_image_is_accepted_with_a_warning
gets UT-IMG-006 and a photo of 400 px. The row changes in the same commit as the code, because a case in the catalogue has to pass as written.

## Approved: P8-16 finds or writes the tests, then moves the rows

UT-RND-012 describes the "Tk" that P5-03 replaces with the taka sign, so it does not go into the catalogue: P5-03 deletes its test.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| IT-APP-001 | No import-time app or engine | P2 | in a fresh interpreter import every `app.*` module except `app.main` | no engine is created and no app is built; `app.db.session` has no `engine`/`SessionLocal` | P1 |
| IT-APP-002 | Dependencies read the serving app | P2 | build two apps with different settings and storages; call /health and an upload on each | each answer uses its own app's settings and storage | P1 |
| IT-APP-003 | Lifespan owns its engine | P2 | start and stop an app built without resources; then one built with resources | the first disposes its engine at shutdown; the second leaves the given engine usable | P2 |
| UT-CFG-002 | Every old name still maps | P2 | for each of the 42 names in the pre-P2-02 `Settings`, set its env var | the value appears in exactly one group field | P1 |
| UT-CFG-003 | Old and prefixed env names | P2 | set `UPLOAD_DIR=/a`; then also `STORAGE_UPLOAD_DIR=/b` | first `settings.storage.upload_dir == "/a"`; with both, `"/b"` | P1 |
| UT-CAT-001 | Catalogue values are the stored strings | P2 | compare each enum member with the values in scene.py, the DB defaults and the schemas | identical sets; `Role.ADMIN == "admin"` | P2 |
| IT-UOW-003 | No email inside a transaction | P2 | sign-up, code and reset emails with a fake sender that looks at the session | no transaction is open when the sender is called | P1 |

Without an ID yet (P2-14; tagged API-AD-009, SEC-AUTHZ-001, SEC-ERR-001 or LINT-API-014 for now):

| Title | Expected | Status |
| --- | --- | --- |
| One error envelope | 401, 403, 404, 405, 413, 422 and 500 all have `error` with code, message, details and request id | approved |
| Cursor pages | following `next_cursor` gives every row once, in order; null on the last page; a new row in between repeats nothing | approved |
| Bad cursor or parameter | a cursor the API did not make, `offset`, `limit` 0 or 201: 422 | approved |
| Foreign cursor | another person's cursor shows only your own rows | approved |
| Operation names | every operation has a unique, chosen `operation_id` | approved |

Without an ID yet, from P2-08 to P3-08 (moved here from the pull request in P5-01; the tests carry the nearest existing ID for now):

| Task | Title | Steps | Expected |
| --- | --- | --- | --- |
| P2-08 | Refusal in a job | see the title | failed after one attempt, same status, code and detail as the request |
| P2-08 | Job without a worker | see the title | finished before the 202 is sent; a crash ends it as failed |
| P2-08 | Unknown job kind | see the title | does not block other jobs |
| P2-08 | Page polling | see the title | shows a failed job's reason; survives five lost polls; stops after five minutes |
| P2-10 | Unreadable picture warnings | draw with a photo or background that cannot be read | the picture is drawn, with a warning for each |
| P2-10 | Unreadable photo in the check | check an ad whose photo cannot be read | the ad check fails on the photo |
| P2-10 | Faults of our own | an error in our own drawing code | raised, never turned into a warning |
| P2-10 | One drawing at a time | several requests draw ads at once | drawn one after the other |
| P2-10 | Text shaping in the log | start the app | one line says whether Raqm is available |
| P2-13 | Not ready | see the title | database or storage down: 503 `not_ready` naming the part, no connection details; `/health` stays 200 |
| P2-13 | Access line | see the title | route, status, duration, request id and user id; no query string or email |
| P2-13 | Error report | see the title | nothing without a DSN; with one, no exception message, log argument or variable |
| P2-15 | No outside call in a transaction (integration) | every service on and faked; sign-up, uploads, ads, backup, restore, deletion | no transaction is open at any storage, mail, DNS or AI call |
| P2-15 | Route shape (static) | read the functions in app/api/v1 | 15 lines or less each; no SQL, no commit |
| P2-15 | Account data (API) | export, import, delete, with wrong password, only admin and bad files | content restored as drafts; 400, 409 and 400 with nothing changed |
| P3-01 | Public id format (unit) | make ids 1 ms apart, and 1,000 in the same ms | version 7, starts with the time, later sorts later, all different |
| P3-01 | Naming convention (static) | read every constraint and index of the models | `pk_`, `fk_`, `uq_`, `ck_`, `ix_` plus the table name |
| P3-01 | Old and new database agree (integration) | upgrade a database with PostgreSQL's own names, and an empty one | same constraint names as the models |
| P3-01 | Previous code can still insert (integration) | insert without a public id after the migration | the database fills one in |
| P3-02 | Identity backfill (integration) | upgrade a database with a seller, an admin and a suspended account; change values; downgrade | every value moves over, and the changed ones move back |
| P3-02 | One account per mailbox (API) | sign up `rina.k@gmail.com`, then `RinaK+shop@googlemail.com` | 409 "already exists" |
| P3-02 | Session details (API) | sign up with a user agent | the user agent and a 64-character digest are stored, not the address |
| P3-03 | Foreign workspace header (API) | send another workspace's id, an unknown one and a malformed one to every workspace route | 404 with the same message |
| P3-03 | Several workspaces (API) | a member of two sends no header | 400 `workspace_required` |
| P3-03 | Previous code inserts (integration) | insert brand, product and ad without a workspace | they land in the owner's workspace |
| P3-03 | Leaving a workspace (API) | an editor deletes their account; an owner with members tries to | the editor's brands stay; the owner gets 409 |
| P3-04 | Duplicate names in old data (integration) | upgrade a database with "Shonar", "SHONAR" and "Shonar (2)" | the second becomes "SHONAR (3)", the others stay |
| P3-04 | Equal original price (API) | create a product with both prices 285; raise a price to its original price | 422 "must be higher" |
| P3-04 | Simultaneous list edits (integration) | two requests change the features of one product | one whole list is stored, never a mixture |
| P3-04 | Restore twice (API) | restore one backup two times | names in use get a number; archived rows keep theirs |
| P3-05 | Same photo twice (integration) | upload one photo to two products of a shop, and to another shop | one row per shop, bytes stored once |
| P3-05 | Two uploads at once (integration) | register one picture in two transactions at the same moment | both get the same row |
| P3-05 | File in use (integration) | delete a linked file; link a file of another workspace | the database refuses |
| P3-05 | Bytes first (integration) | fail after the bytes are stored | no row; the bytes are still there |
| P3-05 | Old drawings (API) | edit an ad, then delete the account | every drawing is gone; a photo another shop uses stays |
| P3-06 | Dry run (integration) | run without the setting | same numbers, nothing deleted |
| P3-06 | Deleted files (integration) | rows marked 6 and 8 days ago; marked but still linked | only the unlinked 8-day row goes, with its bytes |
| P3-06 | Shared bytes (integration) | one of two workspaces' rows expires | the row goes, the bytes stay |
| P3-06 | Upload during the clean-up (integration) | store the same picture again just before it is deleted | the bytes stay |
| P3-06 | Once a day (integration) | queue twice; while one waits; after 23 hours; later | one job a day |
| P3-07 | Going back (API) | approve v1; edit; revert to 1 | v3 with the words and picture of v1, draft, not approved; approve is 409 until it is checked |
| P3-07 | Going back, refused (API) | revert to an unknown version; to the current one | 404; 409, and the approval stays |
| P3-07 | Versions never change (integration) | change a stored version | refused |
| P3-07 | Two edits at once (integration, PostgreSQL) | two requests edit version 1 at the same moment | one version 2; the other request gets 409 |
| P3-07 | Replaced pictures (integration) | replace a photo that nothing, an ad, or another product shows; upload it again | marked only in the first case; the mark goes when it is used again |
| P3-08 | Old reports (migration) | upgrade reports with a clean, a failed, an unverifiable and an empty result, and one of content that is gone | runs with the same outcome; none for the last; every ad keeps its status |
| P3-08 | Downgrade after new runs (migration) | upgrade, check ads again, downgrade | old tables hold the new runs; `ads.status` is right; `updated_at` unchanged |
| P3-08 | Reader's rights (integration, PostgreSQL) | read the options of `v_ad_state` | `security_invoker` is on |
| P3-08 | Failed check after approval (API) | approve, change the price, check | `needs_fix`, not approved |

Tests in the baseline that still have no row: adsApi and photoPrep, the first four of cutout, postText, avatarCrop, model, Create and Terms on the web, and five
tests of test_api_signup_code.py. P8-16 drafts rows for them.
