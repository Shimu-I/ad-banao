# app/data

| File | Source | Licence | Updated |
|---|---|---|---|
| disposable_email_blocklist.conf | github.com/disposable-email-domains/disposable-email-domains, commit 5eb01f8 | CC0 1.0 | 2026-12-26 |
| disposable_email_allowlist.conf | ours (upstream has no allow-list) | project | 2026-12-17 |

Used by app/domain/email_policy.py at sign-up (P3-13). `make blocklist` fetches the newest
blocklist and updates its row; the workflow `blocklist.yml` does it every Monday and opens a pull request.
