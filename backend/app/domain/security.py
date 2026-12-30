"""Password hashing and session tokens. Pure functions, standard library only.

Passwords use scrypt with a random salt per password. Session tokens are random and
only their SHA-256 hash is stored, so a copy of the database cannot be used to sign in.
"""

import base64
import hashlib
import hmac
import re
import secrets
from collections.abc import Set as AbstractSet

_N, _R, _P = 2**14, 8, 1
_EMAIL = re.compile(r"^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$")  # domain labels split on dots: linear time

PASSWORD_MIN = 8
PASSWORD_MAX = 128
EMAIL_MAX = 254  # the longest address SMTP allows (RFC 5321 path limit)
_PASSWORD_MIN_DISTINCT = 3


def normalize_email(email: str) -> str:
    """Return the email address trimmed and in lower case."""
    return email.strip().lower()


def is_valid_email(email: str) -> bool:
    """True when the text looks like an email address."""
    return len(email) <= EMAIL_MAX and bool(_EMAIL.match(email))


def password_problem(password: str, email: str = "", common: AbstractSet[str] = frozenset()) -> str | None:
    """Return a plain-language reason the password is not acceptable, or None.

    Args:
        password: The password a person chose.
        email: Their address, which must not be the password.
        common: Well-known passwords in lower case; capital letters do not make one of them safe.
    """
    rules = (
        (len(password) < PASSWORD_MIN, f"Password must be at least {PASSWORD_MIN} characters."),
        (len(password) > PASSWORD_MAX, f"Password must be at most {PASSWORD_MAX} characters."),
        (bool(email) and password.lower() == email.lower(), "Password must not be the same as your email."),
        (password.isdigit(), "Password is only numbers, which is easy to guess. Add some letters."),
        (
            len(set(password)) < _PASSWORD_MIN_DISTINCT,
            "Password repeats too few characters to be safe. Mix letters and numbers.",
        ),
        (
            password.lower() in common,
            "This is one of the most common passwords, so it is easy to guess. Choose a different one.",
        ),
    )
    return next((problem for broken, problem in rules if broken), None)


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def hash_password(password: str) -> str:
    """Return a salted scrypt hash of the password, with its parameters."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    """True when the password matches the stored hash."""
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = hashlib.scrypt(
            password.encode(),
            salt=base64.b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Used when the email is unknown, so a login attempt takes about the same time either way.
DUMMY_HASH = hash_password(secrets.token_urlsafe(8))


def new_session_token() -> str:
    """Return a new random session token for the cookie."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Return the SHA-256 of a session token, the only form stored."""
    return hashlib.sha256(token.encode()).hexdigest()
