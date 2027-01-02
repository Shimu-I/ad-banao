"""Request and response shapes for sign up, sign in and the user profile."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.domain.catalog import Language
from app.domain.security import is_valid_email, normalize_email, password_problem
from app.domain.sentences import say
from app.providers.common_passwords import common_passwords
from app.schemas.types import UtcDateTime
from app.schemas.words import MessageWords


def _clean_email(value: str) -> str:
    """Normalise an email from a form, refusing a NUL character (PostgreSQL text cannot hold one, API-FUZZ-001).

    Without this, a sign-in with a NUL in the email reached the database and failed with a 500 on PostgreSQL.
    """
    if "\x00" in value:
        raise ValueError(say("auth.invalid_email"))
    return normalize_email(value)


def _acceptable_password(value: str, email: str = "") -> str:
    """Refuse a password that is too weak, or one of the most common ones."""
    problem = password_problem(value, email, common_passwords())
    if problem:
        raise ValueError(problem)
    return value


class SignupRequest(BaseModel):
    """The sign-up form."""

    email: str
    password: str
    display_name: str = Field(min_length=1, max_length=100)
    business_name: str | None = Field(default=None, max_length=200)
    # True after the person saw "Did you mean gmail.com?" and kept the address they typed.
    confirm_email_domain: bool = False

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = _clean_email(v)
        if not is_valid_email(v):
            raise ValueError(say("auth.invalid_email"))
        return v

    @field_validator("display_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError(say("form.name_required"))
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str, info: ValidationInfo) -> str:
        return _acceptable_password(v, info.data.get("email", ""))


class LoginRequest(BaseModel):
    """The sign-in form."""

    email: str
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _clean_email(v)


class AdminLoginRequest(BaseModel):
    """The admin sign-in form, with the secret word."""

    email: str
    password: str = Field(max_length=128)
    secret_word: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _clean_email(v)


class UserRead(BaseModel):
    """An account as the API returns it (never the password or secret hashes)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    business_name: str | None
    phone: str | None
    language: str
    role: str
    has_avatar: bool = False
    needs_email_verification: bool  # True when we emailed a code and it has not been entered yet
    created_at: UtcDateTime


class EmailCode(BaseModel):
    """The six-digit email verification code."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^\d{6}$")


class PendingSignupRead(BaseModel):
    """Sign-up answer when email is set up: a code was emailed and no account exists yet (202).

    The page keeps signup_token (in memory only) and sends it back with the code to POST /auth/signup/verify.
    """

    status: Literal["code_sent"] = "code_sent"
    email: str
    signup_token: str
    code_minutes: int
    resend_after: int


class SignupToken(BaseModel):
    """Which sign-up attempt a resend is for."""

    model_config = ConfigDict(extra="forbid")

    signup_token: str = Field(min_length=1, max_length=200)


class SignupCode(SignupToken):
    """The emailed six-digit code for one sign-up attempt."""

    code: str = Field(pattern=r"^\d{6}$")


class UserUpdate(BaseModel):
    """Only the fields that are sent are changed. Send null to clear business name or phone."""

    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    business_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    language: Language | None = None

    @field_validator("display_name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError(say("form.name_empty"))
        return v


class PasswordChange(BaseModel):
    """The password change form."""

    current_password: str = Field(max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _password(cls, v: str) -> str:
        return _acceptable_password(v)


class ForgotPasswordRequest(BaseModel):
    """Ask for a password reset link."""

    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _clean_email(v)


class ResetPasswordRequest(BaseModel):
    """Set a new password with the token from the emailed link."""

    token: str = Field(min_length=20, max_length=200)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _password(cls, v: str) -> str:
        return _acceptable_password(v)


class MessageRead(BaseModel):
    """A plain message for the person."""

    detail: str
    words: MessageWords | None = None


class AccountDelete(BaseModel):
    """Deleting your own account asks for the password again."""

    password: str = Field(max_length=128)
