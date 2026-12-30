# app/data

| File | Source | Licence | Updated |
|---|---|---|---|
| disposable_email_blocklist.conf | github.com/disposable-email-domains/disposable-email-domains, commit 5eb01f8 | CC0 1.0 | 2026-12-26 |
| disposable_email_allowlist.conf | ours (upstream has no allow-list) | project | 2026-12-17 |
| common_passwords.txt | github.com/danielmiessler/SecLists, `Passwords/Common-Credentials/10k-most-common.txt`, commit 7b31b95 | MIT, text in common_passwords.LICENSE.txt | 2026-12-27 |

common_passwords.txt is used when a password is chosen: sign-up, change and reset (P3-18). It is copied unchanged, so it
holds rude words, and entries shorter than the 8 characters a password needs anyway.

The domain lists are used by app/domain/email_policy.py at sign-up (P3-13). `make blocklist` fetches the newest
blocklist and updates its row; the workflow `blocklist.yml` does it every Monday and opens a pull request.
