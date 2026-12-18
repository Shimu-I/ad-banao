# Demo accounts

Four user accounts live in the database so AdBanao can be shown without signing up. **Their passwords are public on purpose.** Never reuse them anywhere real.

| Who | Email | Password | What it shows |
| --- | --- | --- | --- |
| Rina Akter (Bangla) | `rina@demo.adbanao.test` | `Demo-pass-123` | An active user: pickle shop, 2 products, many sign-ins, a failed sign-in, a product archived and restored |
| Karim Hossain | `karim@demo.adbanao.test` | `Demo-pass-123` | An active user: fashion shop, 2 products, a password change, brand edit |
| Nusrat Jahan | `nusrat@demo.adbanao.test` | `Demo-pass-123` | A newcomer, two days old |
| Sabbir Ahmed | `sabbir@demo.adbanao.test` | `Demo-pass-123` | A **suspended** user: cannot sign in ("This account has been suspended"), and the log shows the blocked tries |

## What to show

1. Sign in as Rina or Karim on the home page: profile, dashboard, brands and products.
2. Sign in as Sabbir: the blocked message.
3. Sign in as **your own admin** (see below) on the admin page: numbers, the user list, each user's detail and **activity log** (what each person did, over about two weeks), suspend and reactivate, change a role, CSV downloads.

## How they get there

Start the API with `SEED_DEMO=true`. At start-up `app/demo.py` creates every demo account that is missing, with its brands, products and history. It is safe to repeat: an account that already exists is not touched. Without the variable nothing is created. On Render, add `SEED_DEMO=true` to the service's environment.

To remove them: delete those users in the admin page or in the database. They come back on the next start if `SEED_DEMO` is still true, so switch it off first.

## The admin is not a demo account

There is **no public admin**. Your admin is made from private settings, so no admin password is ever saved in the code or on GitHub.

On Render, open the service, then Environment, and add three variables (type the values yourself, do not share them):

| Variable | Meaning |
| --- | --- |
| `ADMIN_BOOTSTRAP_EMAIL` | The admin's email |
| `ADMIN_BOOTSTRAP_PASSWORD` | Password, 8 or more characters |
| `ADMIN_BOOTSTRAP_SECRET_WORD` | The second password, 8 or more characters |

Save, and Render restarts the service. At start-up `app/bootstrap_admin.py` makes that account an admin (creating it if needed) with that password and secret word. To change them, change the variables and restart. An older public demo admin (`admin@demo.adbanao.test`) is switched off automatically.
