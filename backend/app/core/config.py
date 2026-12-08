"""Application settings, read from environment variables and the repo-root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> the repository root is three folders above this file's folder.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    app_env: str = "development"
    # PostgreSQL is the default everywhere. Locally: `docker compose up -d db` (the start script does it).
    database_url: str = "postgresql://adbanao:adbanao@localhost:5432/adbanao"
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
    gemini_api_key: str = ""
    groq_api_key: str = ""
    # Model names are settings because providers retire models (gemini-2.0-flash shut down on 2026-06-01).
    # Defaults were taken from the providers' pages on 2026-11-26 and not yet tried with a real key.
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_model: str = "llama-3.3-70b-versatile"
    # Email (free Brevo account: 300 a day). BREVO_API_KEY is a private setting on the host. MAIL_FROM_EMAIL must be a
    # sender you confirmed in Brevo. With no key, email is off: nobody is asked to confirm an address.
    brevo_api_key: str = ""
    # Or Gmail (free): turn on 2-step verification on a Gmail account, make an "app password" (16 letters),
    # and set GMAIL_ADDRESS and GMAIL_APP_PASSWORD. Gmail sends up to about 500 a day.
    gmail_address: str = ""
    gmail_app_password: str = ""
    mail_from_email: str = ""
    mail_from_name: str = "AdBanao"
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
        return bool(self.gmail_address and self.gmail_app_password) or bool(self.brevo_api_key and self.mail_from_email)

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
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()


def check_production_settings(settings: Settings) -> None:
    problems = settings.production_problems()
    if problems:
        raise RuntimeError("Unsafe production settings:\n- " + "\n- ".join(problems))
