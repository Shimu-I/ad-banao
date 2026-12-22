# Features

One file per feature: what it does for the person using AdBanao, which stack, frameworks and outside services it
uses, how it works from end to end, and the design decisions behind it with their trade-offs. Wider decisions that
shape the whole app stay in [../adr/](../adr/README.md).

| Feature | File |
| --- | --- |
| Email verification at sign-up (emailed 6-digit code before the account exists) | [email-verification.md](email-verification.md) |
| Notifications (bell, icons, short preview, full-announcement overlay; admin sends to one user or all) | [notifications.md](notifications.md) |
| Report a problem (button in the ad maker, admin Reports page with replies) | [report-a-problem.md](report-a-problem.md) |
| Backup, restore and delete your account (Profile) | [account-data.md](account-data.md) |
| Forgot and reset password (redesigned pages, HTML email) | [password-reset.md](password-reset.md) |
| Admin console as separate pages | [admin-pages.md](admin-pages.md) |
| Page transitions and loading (direction-aware slide, skeleton cards, keep-warm) | [page-transitions.md](page-transitions.md) |
