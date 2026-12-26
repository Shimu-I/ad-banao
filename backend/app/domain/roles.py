"""Roles and the safeguards for changing them. Pure functions, no web or database imports."""

from typing import TypedDict, Unpack

from app.domain.catalog import Role

# Sign-up and sign-in only honor the ADMIN_EMAILS list in these environments.
# In production an admin is made on purpose with the command line (see docs/07-operations.md, Admin console).
BOOTSTRAP_ENVS = ("development", "test")

DEMO_EMAIL_DOMAIN = "@demo.adbanao.test"


SECRET_MIN = 6
SECRET_MAX = 128


def _entries(raw: str) -> dict[str, str | None]:
    """'A@x.com=word, b@y.com' -> {'a@x.com': 'word', 'b@y.com': None}."""
    out: dict[str, str | None] = {}
    for piece in (raw or "").split(","):
        part = piece.strip()
        if not part:
            continue
        email, sep, word = part.partition("=")
        email = email.strip().lower()
        if email:
            out[email] = word.strip() or None if sep else None
    return out


def parse_admin_emails(raw: str) -> frozenset[str]:
    """'A@x.com=word, b@y.com' -> {'a@x.com', 'b@y.com'}. Blank entries are ignored."""
    return frozenset(_entries(raw))


def bootstrap_secret_word(email: str, raw_list: str, app_env: str) -> str | None:
    """The secret word given for this email in ADMIN_EMAILS (development and test only)."""
    if app_env not in BOOTSTRAP_ENVS:
        return None
    return _entries(raw_list).get(email.strip().lower())


def secret_word_problem(word: str, password: str = "") -> str | None:
    """Reason a secret word is not acceptable, or None."""
    word = word.strip()
    if len(word) < SECRET_MIN:
        return f"The secret word must be at least {SECRET_MIN} characters."
    if len(word) > SECRET_MAX:
        return f"The secret word must be at most {SECRET_MAX} characters."
    if password and word == password:
        return "The secret word must be different from the password."
    return None


def is_bootstrap_admin(email: str, raw_list: str, app_env: str) -> bool:
    """True when this email is on the admin list and the environment allows the list."""
    if app_env not in BOOTSTRAP_ENVS:
        return False
    return email.strip().lower() in parse_admin_emails(raw_list)


def is_demo_email(email: str) -> bool:
    """True when the address belongs to a seeded demo account."""
    return email.strip().lower().endswith(DEMO_EMAIL_DOMAIN)


class AccountChange(TypedDict):
    """Who changes whose account, and how that account stands before the change."""

    actor_id: int
    target_id: int
    target_role: str
    target_active: bool


def role_change_problem(*, new_role: str, active_admins: int, **change: Unpack[AccountChange]) -> str | None:
    """Reason an admin may not change this role, or None when it is allowed."""
    if new_role not in Role:
        return "Unknown role."
    if new_role == change["target_role"]:
        return None
    if change["actor_id"] == change["target_id"]:
        return "You cannot change your own role. Ask another admin."
    if change["target_role"] == Role.ADMIN and change["target_active"] and active_admins <= 1:
        return "This is the last active admin. Make another admin first."
    return None


def status_change_problem(*, new_active: bool, active_admins: int, **change: Unpack[AccountChange]) -> str | None:
    """Reason an admin may not suspend or reactivate this account, or None."""
    if new_active == change["target_active"]:
        return None
    if not new_active:
        if change["actor_id"] == change["target_id"]:
            return "You cannot suspend your own account."
        if change["target_role"] == Role.ADMIN and active_admins <= 1:
            return "This is the last active admin. Make another admin first."
    return None
