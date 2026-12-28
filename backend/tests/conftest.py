import os
import tempfile

# Use a throwaway in-memory database and upload folder for every test run. This must
# be set before settings are first read (get_settings caches them); apps build their
# engine from settings, and tests share one engine (tests.support.plugin.shared_engine).
# Set TEST_DATABASE_URL (a PostgreSQL URL) to run the whole suite on PostgreSQL. CI runs both.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
os.environ["DATABASE_URL"] = TEST_DATABASE_URL or "sqlite://"
os.environ["APP_ENV"] = "test"
os.environ["APP_JOB_WORKER"] = "false"  # tests run jobs themselves; a worker thread would race with table resets
os.environ["EMAIL_DNS_CHECK"] = "false"  # no network in tests; cases that need DNS inject a fake resolver
os.environ["AI_MODEL_CHECK"] = "false"  # no network in tests; test_model_lists.py replaces the call
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="adbanao-test-uploads-")
# No built web app: whether an unknown address is a page must not depend on what is in web/dist on this machine. The
# tests of the pages (test_serving_web.py) bring a folder of their own.
os.environ["WEB_DIR"] = tempfile.mkdtemp(prefix="adbanao-test-web-")
os.environ["ADMIN_EMAILS"] = (
    "boss@example.com=boss-secret-1, Second.Boss@Example.com=second-secret-1, nosecret@example.com"
)
# Settings also read the developer's repo-root .env, which may hold real provider keys. Blank them so a
# test never calls an outside service or spends free quota; a test that needs a key sets its own.
for _name in (
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
    "CLOUDFLARE_ACCOUNT_ID",
    "CLOUDFLARE_API_TOKEN",
    "MAILJET_API_KEY",
    "MAILJET_SECRET_KEY",
    "BREVO_API_KEY",
    "SENTRY_DSN",
):
    os.environ[_name] = ""


import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _clean_test_database():
    """A PostgreSQL test database lives on between runs, so start every run from empty tables."""
    if TEST_DATABASE_URL.startswith("postgres"):
        from sqlalchemy import text

        from app.db import models  # noqa: F401
        from app.db.session import Base
        from tests.support.plugin import shared_engine

        engine = shared_engine()

        Base.metadata.drop_all(bind=engine)
        with engine.begin() as conn:
            conn.execute(text("drop table if exists alembic_version"))


# Shared fixtures and fakes (P1-13): db_session, model_factories, app_client, clock, scripted_ai, fake_dns, mail_sink,
# fake_idp, plus seeded random and no outside network for every test. See tests/support/plugin.py.
from tests.support.plugin import *  # noqa: E402, F403
