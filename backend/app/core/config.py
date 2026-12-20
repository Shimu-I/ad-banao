"""Application settings, read from environment variables and the repo-root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> the repository root is three folders above this file's folder.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """All settings, read from the environment and `.env`; secrets default to empty."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    app_env: str = "development"
    # PostgreSQL is the default everywhere. Locally: `docker compose up -d db` (the start script does it).
    # No credentials in code: DATABASE_URL in .env holds them (.env.example has the local value).
    database_url: str = "postgresql://localhost:5432/adbanao"
    frontend_origin: str = "http://localhost:5173"
    # Folder with the pages. The API serves it at "/" when it exists (online: one address for page and API).
    # Empty = the repository's frontend folder.
    frontend_dir: str = ""
    # The React app (built by Vite). Served under /next/ while the old pages still live at "/".
    # Empty = web/dist in the repository.
    web_dir: str = ""
    # SEED_DEMO=true creates the public demo accounts (with some history) at start-up, once. See app/demo.py.
    seed_demo: bool = False
    # Photos: "local" (a folder, development), "database" (inside the app database, no extra account),
    # or "s3" (Cloudflare R2 or any S3-compatible bucket).
    storage_backend: str = "local"
    upload_dir: str = "./uploads"
    s3_bucket: str = ""
    s3_endpoint_url: str = ""  # R2: https://<account id>.r2.cloudflarestorage.com
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_region: str = "auto"
    # AI backgrounds (optional): Cloudflare Workers AI. Both values are private settings on the host. With either
    # one missing the feature is off and the page does not show it. The free plan allows 10,000 Neurons a day.
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_image_model: str = "@cf/black-forest-labs/flux-1-schnell"
    ai_background_daily_limit: int = 5  # per person per day, so the free daily allowance lasts
    gemini_api_key: str = ""
    groq_api_key: str = ""
    # Model names are settings because providers retire models (gemini-2.0-flash shut down on 2026-06-01).
    # gemini-3.5-flash-lite is listed as stable on the Gemini models page (checked 2026-12-16).
    gemini_model: str = "gemini-3.5-flash-lite"
    # Groq shut down llama-3.3-70b-versatile on 2026-08-16 and names openai/gpt-oss-120b as its replacement.
    groq_model: str = "openai/gpt-oss-120b"
    # AI_FAKE=true: a stand-in that writes from the product facts only, for local demos and end-to-end tests without
    # keys or quota. Never online: production_problems() refuses it.
    ai_fake: bool = False
    # Email, all free. Pick one way to send (the first one set wins):
    # 1. GMAIL_SCRIPT_URL + GMAIL_SCRIPT_SECRET: a small Google Apps Script, deployed from the sender's own Gmail,
    #    that sends the mail (docs/mail/gmail-apps-script.md). The app calls it over HTTPS, so it works on Render's
    #    free plan, which blocks outgoing SMTP ports 25, 465 and 587. About 100 emails a day on a free Gmail account.
    # 2. SMTP_USERNAME + SMTP_PASSWORD: plain SMTP, by default Gmail (smtp.gmail.com:587, STARTTLS) with a Google app
    #    password. Works on your own computer and on hosts that allow SMTP; not on Render's free plan.
    # 3. MAILJET_API_KEY + MAILJET_SECRET_KEY or BREVO_API_KEY: older web-API option, kept so a site already set up
    #    with them keeps working. Needs MAIL_FROM_EMAIL.
    # The values are private settings on the host. With none set, email is off: sign-up creates the account at once.
    gmail_script_url: str = ""
    gmail_script_secret: str = ""
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587  # 587 = STARTTLS, 465 = TLS from the start
    smtp_username: str = ""
    smtp_password: str = ""
    mailjet_api_key: str = ""
    mailjet_secret_key: str = ""
    brevo_api_key: str = ""
    mail_from_email: str = ""
    mail_from_name: str = "AdBanao"
    # MAIL_SINK=file: write each email as a JSON file into MAIL_SINK_DIR instead of sending it, for tests and the local
    # end-to-end stack. With APP_ENV=test, GET /test/mail/latest?to=<address> returns the newest one. Never online:
    # production_problems() refuses it.
    mail_sink: str = ""
    mail_sink_dir: str = "./mail-sink"
    # Sign-up refuses email domains with no mail server (MX/A lookup, 2 s timeout). Off in the unit and API tests,
    # which block the network and use a fake resolver where a case needs DNS.
    email_dns_check: bool = True
    log_level: str = "INFO"
    log_json: bool = False  # set LOG_JSON=true online so a log service can read the lines
    # Comma-separated emails that become admins at sign-up or sign-in. Development and test only.
    admin_emails: str = ""
    # The first admin for an online site. Set all three as private settings on the host (never in the repo):
    # ADMIN_BOOTSTRAP_EMAIL, ADMIN_BOOTSTRAP_PASSWORD, ADMIN_BOOTSTRAP_SECRET_WORD. See app/bootstrap_admin.py.
    admin_bootstrap_email: str = ""
    admin_bootstrap_password: str = ""
    admin_bootstrap_secret_word: str = ""
    # Online, the page (app.example.com) and the API (api.example.com) share one site, so the sign-in cookie
    # is sent with both. Set COOKIE_DOMAIN=example.com (leave empty locally).
    cookie_domain: str = ""

    @property
    def email_enabled(self) -> bool:
        """True when a way to send email is configured (Apps Script, SMTP, Mailjet or Brevo), or the mail sink is on."""
        if self.mail_sink:
            return True
        if self.gmail_script_url and self.gmail_script_secret:
            return True
        if self.smtp_username and self.smtp_password:
            return True
        return bool(self.mail_from_email and (self.brevo_api_key or (self.mailjet_api_key and self.mailjet_secret_key)))

    def production_problems(self) -> list[str]:
        """Settings that must not stay at their development values online. Empty list = fine."""
        if self.app_env != "production":
            return []
        problems = []
        if not self.frontend_origin.startswith("https://"):
            problems.append("FRONTEND_ORIGIN must be an https:// address.")
        if not self.database_url.startswith(("postgresql://", "postgres://", "postgresql+psycopg://")):
            problems.append("DATABASE_URL must be a PostgreSQL address.")
        if "adbanao:adbanao@" in self.database_url:
            problems.append("DATABASE_URL still uses the development password.")
        if self.storage_backend not in ("s3", "database"):
            problems.append(
                "STORAGE_BACKEND must be database or s3 online (a container's disk is erased on every deploy)."
            )
        elif self.storage_backend == "s3" and not (
            self.s3_bucket and self.s3_access_key_id and self.s3_secret_access_key
        ):
            problems.append(
                "S3_BUCKET, S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY are required with STORAGE_BACKEND=s3."
            )
        if self.admin_emails:
            problems.append("ADMIN_EMAILS must be empty (it is ignored online; create admins another way).")
        if self.ai_fake:
            problems.append("AI_FAKE must be off online (it replaces real AI text with test text).")
        if self.mail_sink:
            problems.append("MAIL_SINK must be empty online (it writes emails to disk instead of sending them).")
        return problems


@lru_cache
def get_settings() -> Settings:
    """Return the settings, read once and cached."""
    return Settings()


def check_production_settings(settings: Settings) -> None:
    """Refuse to start in production with unsafe settings, saying which ones."""
    problems = settings.production_problems()
    if problems:
        raise RuntimeError("Unsafe production settings:\n- " + "\n- ".join(problems))
