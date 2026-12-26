# Send sign-up codes from your own Gmail (free)

Render's free web service blocks outgoing SMTP (ports 25, 465, 587), so the live site cannot talk to Gmail's
SMTP server. A small Google Apps Script can send the mail instead. The app calls it over HTTPS, which Render allows.
Free Gmail accounts can send about 100 emails a day this way
([Google's quota page](https://developers.google.com/apps-script/guides/services/quotas)).

## One-time setup (about 5 minutes)

1. Sign in to the Gmail account the codes should come from, then open <https://script.google.com> and choose **New project**.
2. Delete what is in the editor and paste this:

   ```js
   const SECRET = PropertiesService.getScriptProperties().getProperty("SECRET");

   function doPost(e) {
     try {
       const data = JSON.parse(e.postData.contents);
       if (!SECRET || data.secret !== SECRET) return out({ ok: false, error: "wrong secret" });
       if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.to || "")) return out({ ok: false, error: "bad address" });
       MailApp.sendEmail({
         to: data.to,
         subject: String(data.subject || "").slice(0, 200),
         body: String(data.text || "").slice(0, 5000),
         htmlBody: data.html ? String(data.html).slice(0, 20000) : undefined,
         name: String(data.name || "AdBanao").slice(0, 60),
       });
       return out({ ok: true });
     } catch (err) {
       return out({ ok: false, error: String(err).slice(0, 200) });
     }
   }

   function out(obj) {
     return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
   }
   ```

3. Open **Project Settings** (gear icon) → **Script properties** → **Add script property**: name `SECRET`, value a long
   random text (for example 40 random letters and digits). Save.
4. Click **Deploy** → **New deployment** → type **Web app**. Set **Execute as: Me** and **Who has access: Anyone**.
   Deploy, and allow the permission screen (it asks to send email as you).
5. Copy the **Web app URL**. It looks like `https://script.google.com/macros/s/AKfy.../exec`.

"Anyone" only means anyone who knows the URL **and** the secret can call it; the script refuses every call without the
secret.

## Tell the app

Set these two as private settings on the host (on Render: your service → Environment):

| Setting | Value |
| --- | --- |
| `GMAIL_SCRIPT_URL` | the Web app URL from step 5 |
| `GMAIL_SCRIPT_SECRET` | the same text you put in `SECRET` |

The logo in the email (green square, white "a.") is drawn with a coloured table cell and text, not a picture, so it
shows even when the mail app hides pictures (Gmail always does for mail in Spam, and elsewhere until the reader presses
"Display images"). Nothing needs to be set for it.

Optional: `MAIL_FROM_NAME` (default `AdBanao`) is the sender name people see.

If you change the script later (for example to add the `htmlBody` line above, which gives the email its logo and
layout), use **Deploy → Manage deployments → edit (pencil) → Version: New version → Deploy** so the URL stays the same.
Without the `htmlBody` line the app still works; emails are sent as plain text.

## Why a new Gmail sender can land in spam

The app sends a clear subject, a proper HTML + plain-text message and no links, which is all it can do for free. But a
brand-new sending address has no reputation yet, so Gmail may still put the first emails in Spam. Opening one and
pressing **Report not spam** teaches Gmail, and later codes usually land in the inbox. Nothing in the app can force it.

## Other free ways (all optional, tried in this order if the one before fails)

1. **Gmail SMTP** – `SMTP_USERNAME` (your Gmail address) and `SMTP_PASSWORD` (a Google
   [app password](https://myaccount.google.com/apppasswords); needs 2-step verification). `SMTP_HOST` and `SMTP_PORT`
   default to `smtp.gmail.com` and `587`. Works on your own computer; **not** on Render's free plan.
2. **Mailjet** – `MAILJET_API_KEY`, `MAILJET_SECRET_KEY`, `MAIL_FROM_EMAIL`. Mailjet asks for a domain you own, so the
   shared `onrender.com` address is not accepted.
3. **Brevo** – `BREVO_API_KEY`, `MAIL_FROM_EMAIL`. It replaces a Gmail sender with an address of its own, so it needs a domain too.

Why (SPF, DKIM and DMARC), and what to set up once there is a domain: [07-operations.md](../07-operations.md#sending-email).

With none of these set, email is off and sign-up creates the account at once, with no code.

## Tests

`MAIL_SINK=file` (with `MAIL_SINK_DIR`) keeps each email as a file instead of sending it; with `APP_ENV=test`,
`GET /test/mail/latest?to=<address>` returns the newest one. This is how the Selenium and Newman tests read the code.
