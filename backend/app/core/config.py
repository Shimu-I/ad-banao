"""Application settings, read from environment variables and the repo-root .env file.

`Settings` is composed of one group per concern: `app`, `database`, `storage`, `ai`, `mail` and `auth`. Each group reads
its own environment variables with its prefix (`STORAGE_BACKEND`, `AI_GEMINI_API_KEY`, `MAIL_FROM_EMAIL`, ...).
The names used before the groups existed (`UPLOAD_DIR`, `GEMINI_API_KEY`, `COOKIE_DOMAIN`, ...) still work: each
such field lists its old name as a second alias, so existing `.env` files and host settings need no change. When both
are set, the prefixed name wins.

App code reads settings through the groups (`settings.ai.groq_model`). The old flat names also still work as keyword
arguments and attributes of `Settings` (`Settings(ai_fake=True).groq_model`), for scripts and tests written before.
"""

from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> the repository root is three folders above this file's folder.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"

SettingValue = str | int | bool
"""The type of every setting."""


def _env(new: str, old: str) -> AliasChoices:
    """The environment names of a field whose name before the groups (old) did not carry the group prefix (new)."""
    return AliasChoices(new, old)


def chain_names(chain: str) -> list[str]:
    """The provider names in a comma-separated setting, in order."""
    return [name.strip() for name in chain.split(",") if name.strip()]


class AppSettings(BaseSettings):
    """The running site: environment, the page's origin, the built React app, logging and demo data (APP_*)."""

    model_config = SettingsConfigDict(env_prefix="APP_", env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    env: str = "development"
    frontend_origin: str = Field(
        default="http://localhost:5173", validation_alias=_env("app_frontend_origin", "frontend_origin")
    )
    # The React app (built by Vite). Served at /; addresses that begin with /next, as they did before, lead there.
    # Empty = web/dist in the repository.
    web_dir: str = Field(default="", validation_alias=_env("app_web_dir", "web_dir"))
    # SEED_DEMO=true creates the public demo accounts (with some history) at start-up, once. See app/demo.py.
    seed_demo: bool = Field(default=False, validation_alias=_env("app_seed_demo", "seed_demo"))
    log_level: str = Field(default="INFO", validation_alias=_env("app_log_level", "log_level"))
    # LOG_JSON=true online, so a log service can read the lines.
    log_json: bool = Field(default=False, validation_alias=_env("app_log_json", "log_json"))
    # Where error reports go (app/core/error_reporting.py). Empty = no reports; nothing else changes.
    sentry_dsn: str = Field(default="", validation_alias=_env("app_sentry_dsn", "sentry_dsn"))
    # APP_JOB_WORKER=false: no worker thread, long work runs inside the request. Always so on SQLite (ADR 0012).
    job_worker: bool = True
    # APP_RATE_LIMITS=false: no 429 for many tries (test stacks, where every user shares one address). Never online:
    # production_problems() refuses it.
    rate_limits: bool = True
    # The request header in which the host's own proxy writes the visitor's address, for hosts where the first
    # X-Forwarded-For entry can be made up by the visitor. Empty = the address of the connection. Name only a header
    # that the proxy always overwrites; otherwise anyone can pretend to be a new address on every try.
    client_ip_header: str = ""


class DatabaseSettings(BaseSettings):
    """The database connection (DATABASE_*)."""

    model_config = SettingsConfigDict(env_prefix="DATABASE_", env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    # PostgreSQL is the default everywhere. Locally: `docker compose up -d db` (the start script does it).
    # No credentials in code: DATABASE_URL in .env holds them (.env.example has the local value).
    url: str = "postgresql://localhost:5432/adbanao"


class StorageSettings(BaseSettings):
    """Where uploaded files are kept (STORAGE_*)."""

    model_config = SettingsConfigDict(env_prefix="STORAGE_", env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    # "local" (a folder, development), "database" (inside the app database, no extra account),
    # or "s3" (Supabase Storage or any S3-compatible bucket).
    backend: str = "local"
    upload_dir: str = Field(default="./uploads", validation_alias=_env("storage_upload_dir", "upload_dir"))
    s3_bucket: str = Field(default="", validation_alias=_env("storage_s3_bucket", "s3_bucket"))
    # Supabase Storage: https://<project ref>.storage.supabase.co/storage/v1/s3
    s3_endpoint_url: str = Field(default="", validation_alias=_env("storage_s3_endpoint_url", "s3_endpoint_url"))
    s3_access_key_id: str = Field(default="", validation_alias=_env("storage_s3_access_key_id", "s3_access_key_id"))
    s3_secret_access_key: str = Field(
        default="", validation_alias=_env("storage_s3_secret_access_key", "s3_secret_access_key")
    )
    s3_region: str = Field(default="auto", validation_alias=_env("storage_s3_region", "s3_region"))
    # True: https://host/bucket/key, which Supabase Storage needs. False: https://bucket.host/key.
    s3_path_style: bool = Field(default=True, validation_alias=_env("storage_s3_path_style", "s3_path_style"))
    # STORAGE_GC_DELETE=true: the daily clean-up deletes pictures that nothing uses. Otherwise it only logs what it
    # would delete. Leave it off where several databases share one folder or bucket: each sees only its own pictures.
    gc_delete: bool = False

    @property
    def image_origin(self) -> str:
        """The origin that signed picture addresses point to, for the page's image policy; empty when there are none."""
        address = urlsplit(self.s3_endpoint_url)
        if self.backend != "s3" or not address.netloc:
            return ""
        return f"{address.scheme}://{'' if self.s3_path_style else self.s3_bucket + '.'}{address.netloc}"


class AiSettings(BaseSettings):
    """AI text and AI backgrounds (AI_*). With no key set the app writes basic text and offers no AI backgrounds."""

    model_config = SettingsConfigDict(env_prefix="AI_", env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    gemini_api_key: str = Field(default="", validation_alias=_env("ai_gemini_api_key", "gemini_api_key"))
    groq_api_key: str = Field(default="", validation_alias=_env("ai_groq_api_key", "groq_api_key"))
    # Model names are settings because providers retire models (gemini-2.0-flash shut down on 2026-06-01).
    # gemini-3.5-flash-lite is listed as stable on the Gemini models page (checked 2026-12-16).
    gemini_model: str = Field(default="gemini-3.5-flash-lite", validation_alias=_env("ai_gemini_model", "gemini_model"))
    # Groq shut down llama-3.3-70b-versatile on 2026-08-16 and names openai/gpt-oss-120b as its replacement.
    groq_model: str = Field(default="openai/gpt-oss-120b", validation_alias=_env("ai_groq_model", "groq_model"))
    # AI_FAKE=true: a stand-in that writes from the product facts only, for local demos and end-to-end tests without
    # keys or quota. Never online: production_problems() refuses it.
    fake: bool = False
    # AI backgrounds (optional): Cloudflare Workers AI. Both values are private settings on the host. With either
    # one missing the feature is off and the page does not show it. The free plan allows 10,000 Neurons a day.
    cloudflare_account_id: str = Field(
        default="", validation_alias=_env("ai_cloudflare_account_id", "cloudflare_account_id")
    )
    cloudflare_api_token: str = Field(
        default="", validation_alias=_env("ai_cloudflare_api_token", "cloudflare_api_token")
    )
    cloudflare_image_model: str = Field(
        default="@cf/black-forest-labs/flux-1-schnell",
        validation_alias=_env("ai_cloudflare_image_model", "cloudflare_image_model"),
    )
    # At start-up, ask each service with a key whether it still offers its models, and warn in the log if not (REG-001).
    model_check: bool = True
    background_daily_limit: int = 5  # per person per day, so the free daily allowance lasts
    variants_daily_limit: int = Field(default=20, ge=0)  # sets of three ads per person per day; each stores pictures
    # OpenRouter lends free models from several hosts; which ones changes often: https://openrouter.ai/models?q=free
    # (checked 2026-12-25, no free gpt-oss-120b any more). The same key can pay for others, so only ":free" is accepted.
    openrouter_api_key: str = Field(default="", validation_alias=_env("ai_openrouter_api_key", "openrouter_api_key"))
    openrouter_model: str = Field(
        default="google/gemma-4-31b-it:free",
        pattern=r":free$",
        validation_alias=_env("ai_openrouter_model", "openrouter_model"),
    )
    # The same Cloudflare keys also write ad text and check photos. JSON mode works only with some models:
    # https://developers.cloudflare.com/workers-ai/features/json-mode/ (checked 2026-12-25).
    cloudflare_text_model: str = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    # The account's owner must accept Meta's licence once before this model answers (docs/05-ai-engine.md).
    cloudflare_vision_model: str = "@cf/meta/llama-3.2-11b-vision-instruct"
    # Which providers do a task, in the order they are tried; one without a key is left out. Empty = no AI for the task.
    copy_chain: str = "gemini,groq,openrouter,cloudflare"
    vision_chain: str = "cloudflare,gemini"  # whoever gets a copy of a photo is named on the privacy page
    # The most calls a day (UTC) to each provider, all people and tasks together. Groq's free plan allows 100 a day for
    # gpt-oss-120b (checked 2026-12-25). Google shows its limit only in AI Studio, so 500 is a guess to adjust there.
    # OpenRouter allows 50 calls a day without buying credit.
    # Cloudflare allows 10,000 Neurons a day, about 75 for one ad text; 60 calls leave half for the backgrounds.
    gemini_daily_budget: int = Field(default=500, ge=0)
    groq_daily_budget: int = Field(default=100, ge=0)
    openrouter_daily_budget: int = Field(default=50, ge=0)
    cloudflare_daily_budget: int = Field(default=60, ge=0)
    # Paintings a day that fit in the other half (one 1024 px picture in 6 steps takes about 77 Neurons, checked
    # 2026-12-31). Only the nightly job below stops at it; a person has background_daily_limit.
    cloudflare_daily_paintings: int = Field(default=60, ge=0)
    # From 20:00 UTC the job worker paints backgrounds for all ads with what is left of both Cloudflare budgets.
    library_fill: bool = True

    @field_validator("copy_chain", "vision_chain")
    @classmethod
    def _known_providers(cls, chain: str, info: ValidationInfo) -> str:
        """Refuse a misspelt name at start-up instead of leaving that provider out without a word."""
        known = {"cloudflare", "gemini"} | ({"groq", "openrouter"} if info.field_name == "copy_chain" else set())
        if unknown := set(chain_names(chain)) - known:
            raise ValueError(f"unknown provider {', '.join(sorted(unknown))}; choose from {', '.join(sorted(known))}")
        return chain


class MailSettings(BaseSettings):
    """Sending email (MAIL_*). All free; the first way that is set up wins.

    1. GMAIL_SCRIPT_URL + GMAIL_SCRIPT_SECRET: a small Google Apps Script, deployed from the sender's own Gmail, that
       sends the mail (docs/mail/gmail-apps-script.md). The app calls it over HTTPS, so it works on Render's free plan,
       which blocks outgoing SMTP ports 25, 465 and 587. About 100 emails a day on a free Gmail account.
    2. SMTP_USERNAME + SMTP_PASSWORD: plain SMTP, by default Gmail (smtp.gmail.com:587, STARTTLS) with a Google app
       password. Works on your own computer and on hosts that allow SMTP; not on Render's free plan.
    3. MAILJET_API_KEY + MAILJET_SECRET_KEY or BREVO_API_KEY: older web-API option, kept so a site already set up with
       them keeps working. Needs MAIL_FROM_EMAIL.
    The values are private settings on the host. With none set, email is off: sign-up creates the account at once.
    """

    model_config = SettingsConfigDict(env_prefix="MAIL_", env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    gmail_script_url: str = Field(default="", validation_alias=_env("mail_gmail_script_url", "gmail_script_url"))
    gmail_script_secret: str = Field(
        default="", validation_alias=_env("mail_gmail_script_secret", "gmail_script_secret")
    )
    smtp_host: str = Field(default="smtp.gmail.com", validation_alias=_env("mail_smtp_host", "smtp_host"))
    smtp_port: int = Field(default=587, validation_alias=_env("mail_smtp_port", "smtp_port"))  # 587 STARTTLS, 465 TLS
    smtp_username: str = Field(default="", validation_alias=_env("mail_smtp_username", "smtp_username"))
    smtp_password: str = Field(default="", validation_alias=_env("mail_smtp_password", "smtp_password"))
    mailjet_api_key: str = Field(default="", validation_alias=_env("mail_mailjet_api_key", "mailjet_api_key"))
    mailjet_secret_key: str = Field(default="", validation_alias=_env("mail_mailjet_secret_key", "mailjet_secret_key"))
    brevo_api_key: str = Field(default="", validation_alias=_env("mail_brevo_api_key", "brevo_api_key"))
    from_email: str = ""
    from_name: str = "AdBanao"
    # MAIL_SINK=file: write each email as a JSON file into MAIL_SINK_DIR instead of sending it, for tests and the local
    # end-to-end stack. With APP_ENV=test, GET /test/mail/latest?to=<address> returns the newest one. Never online:
    # production_problems() refuses it.
    sink: str = ""
    sink_dir: str = "./mail-sink"

    @property
    def enabled(self) -> bool:
        """True when a way to send email is configured (Apps Script, SMTP, Mailjet or Brevo), or the mail sink is on."""
        if self.sink:
            return True
        if self.gmail_script_url and self.gmail_script_secret:
            return True
        if self.smtp_username and self.smtp_password:
            return True
        return bool(self.from_email and (self.brevo_api_key or (self.mailjet_api_key and self.mailjet_secret_key)))


class AuthSettings(BaseSettings):
    """Accounts, admins and the sign-in cookie (AUTH_*)."""

    model_config = SettingsConfigDict(env_prefix="AUTH_", env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    # Comma-separated emails that become admins at sign-up or sign-in. Development and test only.
    admin_emails: str = Field(default="", validation_alias=_env("auth_admin_emails", "admin_emails"))
    # The first admin for an online site. Set all three as private settings on the host (never in the repo):
    # ADMIN_BOOTSTRAP_EMAIL, ADMIN_BOOTSTRAP_PASSWORD, ADMIN_BOOTSTRAP_SECRET_WORD. See app/bootstrap_admin.py.
    admin_bootstrap_email: str = Field(
        default="", validation_alias=_env("auth_admin_bootstrap_email", "admin_bootstrap_email")
    )
    admin_bootstrap_password: str = Field(
        default="", validation_alias=_env("auth_admin_bootstrap_password", "admin_bootstrap_password")
    )
    admin_bootstrap_secret_word: str = Field(
        default="", validation_alias=_env("auth_admin_bootstrap_secret_word", "admin_bootstrap_secret_word")
    )
    # Online, the page (app.example.com) and the API (api.example.com) share one site, so the sign-in cookie
    # is sent with both. Set COOKIE_DOMAIN=example.com (leave empty locally).
    cookie_domain: str = Field(default="", validation_alias=_env("auth_cookie_domain", "cookie_domain"))
    # Sign-up refuses email domains with no mail server (MX/A lookup, 2 s timeout). Off in the unit and API tests,
    # which block the network and use a fake resolver where a case needs DNS.
    email_dns_check: bool = Field(default=True, validation_alias=_env("auth_email_dns_check", "email_dns_check"))


GROUPS: dict[str, type[BaseSettings]] = {
    "app": AppSettings,
    "database": DatabaseSettings,
    "storage": StorageSettings,
    "ai": AiSettings,
    "mail": MailSettings,
    "auth": AuthSettings,
}


def _flat_names() -> dict[str, tuple[str, str]]:
    """Map each name used before the groups (its old environment name, lower case) to its group and field."""
    names: dict[str, tuple[str, str]] = {}
    for group, model in GROUPS.items():
        prefix = str(model.model_config.get("env_prefix", "")).lower()
        for field, info in model.model_fields.items():
            alias = info.validation_alias
            old = str(alias.choices[-1]) if isinstance(alias, AliasChoices) else prefix + field
            names[old] = (group, field)
    return names


class Settings:
    """All settings, one group per concern; read from the environment and `.env`, secrets default to empty.

    Args:
        _env_file: The .env file to read; None reads the environment only (tests). Default: the repo-root .env.
        **values: Values that win over the environment, by the names used before the groups (`ai_fake=True`).
    """

    FLAT_NAMES: ClassVar[dict[str, tuple[str, str]]] = _flat_names()

    app: AppSettings
    database: DatabaseSettings
    storage: StorageSettings
    ai: AiSettings
    mail: MailSettings
    auth: AuthSettings

    def __init__(self, _env_file: Path | str | None = ENV_FILE, **values: SettingValue) -> None:
        """Read every group, passing each of the given values to the group that owns it."""
        unknown = sorted(set(values) - set(self.FLAT_NAMES))
        if unknown:
            raise TypeError(f"Unknown settings: {', '.join(unknown)}")
        given: dict[str, dict[str, Any]] = {group: {} for group in GROUPS}
        for name, value in values.items():
            group, field = self.FLAT_NAMES[name]
            given[group][field] = value
        self.app = AppSettings(_env_file=_env_file, **given["app"])
        self.database = DatabaseSettings(_env_file=_env_file, **given["database"])
        self.storage = StorageSettings(_env_file=_env_file, **given["storage"])
        self.ai = AiSettings(_env_file=_env_file, **given["ai"])
        self.mail = MailSettings(_env_file=_env_file, **given["mail"])
        self.auth = AuthSettings(_env_file=_env_file, **given["auth"])

    if not TYPE_CHECKING:  # hidden from mypy, so app code that still uses a flat name fails type checking

        def __getattr__(self, name: str) -> SettingValue:
            """Read a setting by its name from before the groups (`settings.groq_model`); app code uses the groups."""
            flat = type(self).FLAT_NAMES.get(name)
            if flat is None:
                raise AttributeError(f"{type(self).__name__} has no setting {name!r}")
            return getattr(getattr(self, flat[0]), flat[1])

    @property
    def email_enabled(self) -> bool:
        """True when email can be sent (see MailSettings.enabled)."""
        return self.mail.enabled

    def production_problems(self) -> list[str]:
        """Settings that must not stay at their development values online. Empty list = fine."""
        if self.app.env != "production":
            return []
        problems = []
        if not self.app.frontend_origin.startswith("https://"):
            problems.append("FRONTEND_ORIGIN must be an https:// address.")
        if not self.database.url.startswith(("postgresql://", "postgres://", "postgresql+psycopg://")):
            problems.append("DATABASE_URL must be a PostgreSQL address.")
        if "adbanao:adbanao@" in self.database.url:
            problems.append("DATABASE_URL still uses the development password.")
        storage = self.storage
        if storage.backend not in ("s3", "database"):
            problems.append(
                "STORAGE_BACKEND must be database or s3 online (a container's disk is erased on every deploy)."
            )
        elif storage.backend == "s3" and not (
            storage.s3_bucket and storage.s3_access_key_id and storage.s3_secret_access_key
        ):
            problems.append(
                "S3_BUCKET, S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY are required with STORAGE_BACKEND=s3."
            )
        elif storage.backend == "database" and storage.s3_bucket:
            problems.append("STORAGE_BACKEND must be s3 once S3_BUCKET is set (new photos would miss the bucket).")
        if self.auth.admin_emails:
            problems.append("ADMIN_EMAILS must be empty (it is ignored online; create admins another way).")
        if self.ai.fake:
            problems.append("AI_FAKE must be off online (it replaces real AI text with test text).")
        if not self.app.rate_limits:
            problems.append("APP_RATE_LIMITS must stay on online (without it passwords can be guessed freely).")
        if self.mail.sink:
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
