# Demo accounts

Four accounts and one admin live in the database so AdBanao can be shown without signing up. **Their passwords are public on purpose.** Never reuse them anywhere real.

| Who | Email | Password | What it shows |
| --- | --- | --- | --- |
| Rina Akter (Bangla) | `rina@demo.adbanao.test` | `Demo-pass-123` | An active user: pickle shop, 2 products, many sign-ins, a failed sign-in, a product archived and restored |
| Karim Hossain | `karim@demo.adbanao.test` | `Demo-pass-123` | An active user: fashion shop, 2 products, a password change, brand edit |
| Nusrat Jahan | `nusrat@demo.adbanao.test` | `Demo-pass-123` | A newcomer, two days old |
| Sabbir Ahmed | `sabbir@demo.adbanao.test` | `Demo-pass-123` | A **suspended** user: cannot sign in ("This account has been suspended"), and the log shows the blocked tries |
| Demo Admin | `admin@demo.adbanao.test` | `Demo-pass-123` and secret word `banao-demo-secret` | The admin page: sign in at `/next/admin-login` |

## What to show

1. Sign in as Rina or Karim on the home page: profile, dashboard, brands and products.
2. Sign in as Sabbir: the blocked message.
3. Sign in as the admin on the admin page: numbers, the user list, each user's detail and **activity log** (what each person did, over about two weeks), suspend and reactivate, change a role, CSV downloads.

## How they get there

Start the API with `SEED_DEMO=true`. At start-up `app/demo.py` creates every demo account that is missing, with its brands, products and history. It is safe to repeat: an account that already exists is not touched. Without the variable nothing is created. On Render, add `SEED_DEMO=true` to the service's environment.

To remove them: delete those users in the admin page or in the database. They come back on the next start if `SEED_DEMO` is still true, so switch it off first.
