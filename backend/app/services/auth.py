"""AuthService: sign-up, sign-in, sessions, emailed codes and links, and passwords.

Built like AdService (ADR 0018): units of work on the request's session, activity lines after commit, and no email
sent or DNS asked inside a transaction the service opened. Methods that sign somebody in return the new session token;
putting it in a cookie is the router's job.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import NoReturn

from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.core.errors import (
    AppError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitedError,
    UnauthorizedError,
    UnavailableError,
    UpstreamError,
    ValidationFailedError,
)
from app.db.models import User, UserSession
from app.domain import email_policy, events, mail_templates
from app.domain import one_time_codes as otc
from app.domain.catalog import Role
from app.domain.email_policy import canonical_email
from app.domain.events import DomainEvent
from app.domain.roles import bootstrap_secret_word, is_bootstrap_admin
from app.domain.security import DUMMY_HASH, hash_password, hash_token, new_session_token, verify_password
from app.domain.sessions import LIFETIME, Browser, has_ended, should_mark_seen
from app.providers.mail import MailError, send_mail
from app.repositories import SessionRepository, UserRepository, WorkspaceRepository
from app.schemas.auth import (
    AdminLoginRequest,
    LoginRequest,
    PasswordChange,
    PendingSignupRead,
    ResetPasswordRequest,
    SignupCode,
    SignupRequest,
    UserRead,
)
from app.services import notifications as notes
from app.services import one_time_links, pending_signups
from app.services.accounts import read_account
from app.services.uow import UnitOfWork

EMAIL_TAKEN = "An account with this email already exists."
SIGNUP_GONE = "This sign-up has expired. Fill in the form again."
SUSPENDED = "This account has been suspended. Contact support."
RESET_LINK_INVALID = "This reset link has expired or was already used. Ask for a new one."
NOT_SENT = "We could not send the email. Try again in a minute."

_EMAIL_REFUSALS = {
    email_policy.DISPOSABLE_DOMAIN: (
        "disposable_email",
        "Use a permanent email address; temporary inboxes cannot sign up.",
    ),
    email_policy.UNDELIVERABLE_DOMAIN: (
        "undeliverable_domain",
        "This email domain cannot receive mail. Check the address.",
    ),
    email_policy.SPECIAL_USE_DOMAIN: ("special_use_domain", "This email domain is reserved and cannot receive mail."),
    email_policy.TYPO_SUSPECTED: ("email_typo", "Check the email domain: did you mean the suggested one?"),
    email_policy.INVALID_SYNTAX: ("invalid_email", "Enter a valid email address."),
}

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SignedIn:
    """An account that was just signed in, with the token of its new session."""

    account: UserRead
    token: str


class AuthService:
    """The sign-up, sign-in, email and password use cases for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        settings: The app's settings: whether email is set up, and the development admin list.
        browser: Who is asking; a session that is started remembers it.
    """

    def __init__(self, units: Callable[[], UnitOfWork], settings: Settings, browser: Browser | None = None) -> None:
        """Keep the request's resources."""
        self._units = units
        self._settings = settings
        self._browser = browser or Browser()

    # --- sign-up -------------------------------------------------------------------------------------------------

    def sign_up(self, command: SignupRequest, policy: email_policy.EmailPolicy) -> SignedIn | PendingSignupRead:
        """Start a sign-up: email a code when email is set up, else create the account and sign it in at once."""
        verdict = policy.check(command.email, typo_confirmed=command.confirm_email_domain)
        if not verdict.accepted:
            raise _email_refused(verdict)
        with self._units() as uow:
            if UserRepository(uow.session).is_taken(command.email, verdict.canonical):
                raise ConflictError(EMAIL_TAKEN)
            details = pending_signups.Details(
                command.email, hash_password(command.password), command.display_name, command.business_name
            )
            if not self._settings.email_enabled:
                return self._create_account(uow, details, verified=False)
        return self._start_pending(details)

    def confirm_sign_up(self, command: SignupCode) -> SignedIn:
        """Check the emailed code; the right one creates the account, already confirmed, and signs it in."""
        now = datetime.now(UTC)
        with self._units() as uow:
            row = pending_signups.find(uow.session, command.signup_token, now)
            if row is None:
                raise NotFoundError(SIGNUP_GONE)
            before = row.attempts
            result = pending_signups.check(row, command.code, now)
            if not result.accepted:
                row.attempts = result.attempts
                uow.commit()
                raise _code_refused(result, before)
            details = pending_signups.details(row)
            pending_signups.finish(uow.session, details.email)
            if UserRepository(uow.session).is_taken(details.email, canonical_email(details.email)):
                uow.commit()
                raise ConflictError(EMAIL_TAKEN)
            return self._create_account(uow, details, verified=True)

    def resend_sign_up_code(self, signup_token: str) -> None:
        """Email a new code for a sign-up attempt (one a minute, five a day per address); the old one stops working."""
        now = datetime.now(UTC)
        with self._units() as uow:
            row = pending_signups.find(uow.session, signup_token, now)
            if row is None:
                raise NotFoundError(SIGNUP_GONE)
            _check_sign_up_wait(uow, row.email, now)
            email, code = row.email, pending_signups.new_code(row, now)
            uow.commit()
        if not self._send_sign_up_code(email, code):
            raise UpstreamError(NOT_SENT)

    # --- sign-in and sign-out ------------------------------------------------------------------------------------

    def sign_in(self, command: LoginRequest, presented: str | None) -> SignedIn:
        """Check email and password and start a session; `presented` is the token the browser already had."""
        with self._units() as uow:
            user = UserRepository(uow.session).by_email(command.email)
            # Always run one password check so timing does not reveal which emails exist.
            password_ok = verify_password(command.password, (user and user.password_hash) or DUMMY_HASH)
            if user is None or not password_ok:
                # Logged without the typed email, so the log never stores strangers' addresses.
                _refuse(uow, events.LOGIN_FAILED, user, UnauthorizedError("Incorrect email or password."))
            if not user.is_active:
                # Only said after a correct password, so this does not reveal which emails exist.
                _refuse(uow, events.LOGIN_BLOCKED, user, ForbiddenError(SUSPENDED))
            self._apply_bootstrap_admin(user)
            uow.record(DomainEvent(events.LOGIN, user.id))
            return self._start_session(uow, user, presented=presented)

    def admin_sign_in(self, command: AdminLoginRequest, presented: str | None) -> SignedIn:
        """Check email, password and secret word together and start an admin session.

        One message covers every failure, so nothing reveals which part was wrong or whether the email belongs to an
        admin.
        """
        with self._units() as uow:
            user = UserRepository(uow.session).by_email(command.email)
            password_ok = verify_password(command.password, (user and user.password_hash) or DUMMY_HASH)
            if user is not None and password_ok:
                self._apply_bootstrap_admin(user)
            secret_hash = user.admin_secret_hash if user and user.admin_secret_hash else None
            secret_ok = verify_password(command.secret_word.strip(), secret_hash or DUMMY_HASH)
            allowed = bool(user and password_ok and secret_ok and secret_hash and user.role == Role.ADMIN)
            if user is None or not allowed:
                error = UnauthorizedError("Incorrect email, password or secret word.")
                _refuse(uow, events.ADMIN_LOGIN_FAILED, user, error)
            if not user.is_active:
                _refuse(uow, events.LOGIN_BLOCKED, user, ForbiddenError(SUSPENDED))
            uow.record(DomainEvent(events.ADMIN_LOGIN, user.id))
            return self._start_session(uow, user, presented=presented, admin_verified=True)

    def current_session(self, token: str) -> UserSession:
        """The session a cookie token belongs to, with its account; one that is too old or was idle too long is deleted.

        Both rows are taken out of the database session, so reading them later starts no query. The transaction of this
        lookup ends here: left open, it would last through every storage or AI call the request makes.

        Raises:
            UnauthorizedError: The token is unknown, or its session has expired.
        """
        with self._units() as uow:
            sessions = SessionRepository(uow.session)
            row = sessions.by_token_hash(hash_token(token))
            if row is None:
                raise UnauthorizedError("Not signed in")
            now, last_seen = datetime.now(UTC), _aware(row.last_seen_at)
            created, expires = _aware(row.created_at), _aware(row.expires_at)
            if has_ended(created_at=created, last_seen_at=last_seen, expires_at=expires, now=now):
                sessions.delete(row)
                uow.commit()
                raise UnauthorizedError("Session expired. Sign in again.")
            if should_mark_seen(last_seen, now):
                sessions.mark_seen(row.id, now)
                uow.commit()
            for loaded in (row.user, row):
                uow.session.expunge(loaded)
            return row

    def sign_out(self, session_id: int) -> None:
        """End one session."""
        with self._units() as uow:
            sessions = SessionRepository(uow.session)
            row = sessions.get(session_id)
            if row is None:  # another tab signed this browser out in the meantime
                return
            uow.record(DomainEvent(events.LOGOUT, row.user_id))
            sessions.delete(row)
            uow.commit()

    # --- email confirmation --------------------------------------------------------------------------------------

    def send_email_code(self, user_id: int, base_url: str) -> None:
        """Email a new 6-digit code and one-time link (one a minute, five a day); only their hashes are kept."""
        if not self._settings.email_enabled:
            raise UnavailableError("Email is not set up on this server yet.")
        now = datetime.now(UTC)
        with self._units() as uow:
            user = _account(uow, user_id)
            if user.email_verified_at is not None:
                raise ConflictError("This email is already confirmed.")
            sent_today, first_today, last = one_time_links.sends_in_last_day(
                uow.session, user.id, otc.EMAIL_VERIFY, now
            )
            wait = otc.resend_wait_seconds(
                last_sent_at=last, sent_today=sent_today, now=now, first_sent_today_at=first_today
            )
            if wait:
                raise _too_soon(wait, daily_limit=sent_today >= otc.DAILY_SENDS)
            code = otc.new_code()
            token = one_time_links.issue_link(uow.session, user, otc.EMAIL_VERIFY, now, code)
            email = user.email
            uow.commit()
        link = f"{base_url.rstrip('/')}/api/v1/auth/email/verify-link?token={token}"
        text = (
            f"Your AdBanao confirmation code is {code}.\n\nIt works for {otc.CODE_MINUTES} minutes. "
            f"Or open this link to confirm (it works once, for {otc.LINK_MINUTES} minutes):\n{link}\n\n"
            "If you did not sign up, you can ignore this email."
        )
        if not self._deliver("confirmation code", email, f"{code} is your AdBanao code", text):
            raise UpstreamError(NOT_SENT)
        self._record(DomainEvent(events.EMAIL_CODE_SENT, user_id))

    def confirm_email_code(self, user_id: int, code: str) -> UserRead:
        """Confirm the address with the typed code: 10 minutes, 5 wrong tries, then a new code is needed."""
        now = datetime.now(UTC)
        with self._units() as uow:
            user = _account(uow, user_id)
            if user.email_verified_at is not None:
                raise BadRequestError("This email is already confirmed.")
            result, before = one_time_links.check_code(uow.session, user.id, code, now)
            if not result.accepted:
                uow.commit()
                raise _code_refused(result, before)
            _mark_verified(uow, user, now)
            uow.commit()
            return read_account(self._settings, user)

    def confirm_email_link(self, token: str) -> bool:
        """Confirm the address behind an emailed link; False when the link is unknown, used or expired."""
        now = datetime.now(UTC)
        with self._units() as uow:
            row = one_time_links.find_valid_link(uow.session, token, otc.EMAIL_VERIFY, now)
            if row is None:
                return False
            row.consumed_at = now
            user = UserRepository(uow.session).get(row.user_id)
            if user is not None and user.email_verified_at is None:
                _mark_verified(uow, user, now)
            uow.commit()
            return True

    # --- passwords -----------------------------------------------------------------------------------------------

    def change_password(self, session_id: int, command: PasswordChange) -> None:
        """Change the password after checking the current one, and sign out every other browser."""
        with self._units() as uow:
            sessions = SessionRepository(uow.session)
            row = sessions.get(session_id)
            if row is None:
                raise UnauthorizedError("Not signed in")
            user = row.user
            if not verify_password(command.current_password, user.password_hash or DUMMY_HASH):
                raise BadRequestError("Current password is incorrect.")
            user.password_hash = hash_password(command.new_password)
            sessions.end_for_user(user.id, keep_id=row.id)
            uow.record(DomainEvent(events.PASSWORD_CHANGED, user.id))
            uow.commit()

    def request_password_reset(self, email: str, base_url: str) -> None:
        """Email a reset link if the address has an active account; the caller never learns whether it did."""
        if not self._settings.email_enabled:
            return
        now = datetime.now(UTC)
        with self._units() as uow:
            user = UserRepository(uow.session).by_email(email)
            if user is None or not user.is_active:
                return
            sent_today, first_today, last = one_time_links.sends_in_last_day(uow.session, user.id, otc.RESET_LINK, now)
            if otc.resend_wait_seconds(
                last_sent_at=last, sent_today=sent_today, now=now, first_sent_today_at=first_today
            ):
                return
            one_time_links.invalidate_open_links(uow.session, user.id, otc.RESET_LINK, now)
            token = one_time_links.issue_link(uow.session, user, otc.RESET_LINK, now)
            uow.record(DomainEvent(events.PASSWORD_RESET_REQUESTED, user.id))
            uow.commit()
        link = f"{base_url.rstrip('/')}/next/reset?token={token}"
        self._deliver("reset link", email, *mail_templates.password_reset_email(link, otc.LINK_MINUTES))

    def reset_password(self, command: ResetPasswordRequest) -> None:
        """Set a new password from the emailed link, then sign out every browser."""
        now = datetime.now(UTC)
        with self._units() as uow:
            row = one_time_links.find_valid_link(uow.session, command.token, otc.RESET_LINK, now)
            user = UserRepository(uow.session).get(row.user_id) if row is not None else None
            if row is None or user is None or not user.is_active:
                raise BadRequestError(RESET_LINK_INVALID)
            row.consumed_at = now
            user.password_hash = hash_password(command.new_password)
            if user.email_verified_at is None:
                _mark_verified(uow, user, now)  # opening the emailed link proves the person reads this mailbox
            SessionRepository(uow.session).end_for_user(user.id)
            uow.record(DomainEvent(events.PASSWORD_RESET, user.id))
            uow.commit()

    # --- helpers -------------------------------------------------------------------------------------------------

    def _start_pending(self, details: pending_signups.Details) -> PendingSignupRead:
        """Save the attempt, then email its code; an attempt whose email cannot be sent is forgotten."""
        now = datetime.now(UTC)
        with self._units() as uow:
            pending_signups.forget_old(uow.session, now)
            _check_sign_up_wait(uow, details.email, now)
            issued = pending_signups.start(uow.session, details, now)
            uow.commit()
        if not self._send_sign_up_code(details.email, issued.code):
            with self._units() as uow:
                pending_signups.forget(uow.session, issued.token)
                uow.commit()
            raise UpstreamError(NOT_SENT)
        return PendingSignupRead(
            email=details.email,
            signup_token=issued.token,
            code_minutes=otc.CODE_MINUTES,
            resend_after=otc.RESEND_SECONDS,
        )

    def _create_account(self, uow: UnitOfWork, details: pending_signups.Details, *, verified: bool) -> SignedIn:
        """Add the account, tell the admins, sign it in and commit. 409 when the email was taken in the meantime."""
        user = User(
            email=details.email,
            canonical_email=canonical_email(details.email),
            password_hash=details.password_hash,
            display_name=details.display_name,
            business_name=details.business_name,
            email_verified_at=datetime.now(UTC) if verified else None,
        )
        self._apply_bootstrap_admin(user)
        UserRepository(uow.session).add(user)
        try:
            uow.session.flush()
        except IntegrityError:  # two sign-ups with the same email at the same moment
            raise ConflictError(EMAIL_TAKEN) from None
        WorkspaceRepository(uow.session).open(user)
        joined = f"{user.display_name} ({user.email}) just joined."
        notes.notify_admins(uow.session, "New sign-up", joined, notes.KIND_SIGNUP)
        uow.record(DomainEvent(events.SIGNUP, user.id))
        if verified:
            uow.record(DomainEvent(events.EMAIL_VERIFIED, user.id))
        return self._start_session(uow, user)

    def _start_session(
        self, uow: UnitOfWork, user: User, *, presented: str | None = None, admin_verified: bool = False
    ) -> SignedIn:
        """Issue a fresh session token, end the presented one (so a planted cookie never becomes valid) and commit."""
        sessions = SessionRepository(uow.session)
        if presented:
            sessions.end_by_token_hash(hash_token(presented))
        token, now = new_session_token(), datetime.now(UTC)
        sessions.add(
            UserSession(
                user_id=user.id,
                token_hash=hash_token(token),
                created_at=now,
                last_seen_at=now,
                expires_at=now + LIFETIME,
                admin_verified_at=now if admin_verified else None,
                user_agent=self._browser.short_user_agent(),
                ip_hash=self._browser.address_hash(token),
            )
        )
        uow.commit()
        return SignedIn(read_account(self._settings, user), token)

    def _apply_bootstrap_admin(self, user: User) -> None:
        """Development and test only: emails in ADMIN_EMAILS become admins."""
        listed, env = self._settings.auth.admin_emails, self._settings.app.env
        if user.role != Role.ADMIN and is_bootstrap_admin(user.email, listed, env):
            user.role = Role.ADMIN
        word = bootstrap_secret_word(user.email, listed, env)
        if word and user.role == Role.ADMIN and not user.admin_secret_hash:
            user.admin_secret_hash = hash_password(word)

    def _send_sign_up_code(self, email: str, code: str) -> bool:
        sent = self._deliver("sign-up code", email, *mail_templates.signup_code_email(code, otc.CODE_MINUTES))
        if sent:
            self._record(DomainEvent(events.EMAIL_CODE_SENT, None, "sign-up"))
        return sent

    def _deliver(self, what: str, to: str, *content: str) -> bool:
        """Send one email (subject, text and maybe HTML), with no transaction open. False if it could not be sent."""
        try:
            send_mail(self._settings, to, *content)
        except MailError as exc:
            log.warning("Could not send the %s: %s", what, exc)
            return False
        return True

    def _record(self, event: DomainEvent) -> None:
        """Log something that happened outside a transaction."""
        with self._units() as uow:
            uow.record(event)
            uow.commit()


def _account(uow: UnitOfWork, user_id: int) -> User:
    user = UserRepository(uow.session).get(user_id)
    if user is None:
        raise UnauthorizedError("Not signed in")
    return user


def _refuse(uow: UnitOfWork, event: str, user: User | None, error: AppError) -> NoReturn:
    """Log a refused sign-in, then raise the error the person sees."""
    uow.record(DomainEvent(event, user.id if user else None))
    uow.commit()
    raise error


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)  # SQLite returns naive datetimes


def _mark_verified(uow: UnitOfWork, user: User, now: datetime) -> None:
    user.email_verified_at = now
    one_time_links.invalidate_open_links(uow.session, user.id, otc.EMAIL_VERIFY, now)
    uow.record(DomainEvent(events.EMAIL_VERIFIED, user.id))


def _email_refused(verdict: email_policy.EmailVerdict) -> AppError:
    code, message = _EMAIL_REFUSALS[verdict.reason or email_policy.INVALID_SYNTAX]
    return ValidationFailedError(message, code=code, details={"suggestion": verdict.suggestion})


def _code_refused(result: otc.CodeCheck, tries_before: int) -> AppError:
    """Why a typed code was not accepted. The try that locks the code still reads as a wrong code."""
    if result.status is otc.CodeStatus.EXPIRED:
        return BadRequestError("This code has expired. Ask for a new one.")
    if result.status is otc.CodeStatus.LOCKED and tries_before >= otc.MAX_ATTEMPTS:
        return RateLimitedError("Too many wrong tries. Ask for a new code.")
    return BadRequestError("That code is not right.")


def _check_sign_up_wait(uow: UnitOfWork, email: str, now: datetime) -> None:
    wait = pending_signups.wait_seconds(uow.session, email, now)
    if wait:
        raise _too_soon(wait, daily_limit=wait > otc.RESEND_SECONDS)


def _too_soon(wait: int, *, daily_limit: bool) -> RateLimitedError:
    message = (
        "You asked for five codes today. Try again tomorrow."
        if daily_limit
        else f"Please wait {wait} seconds before asking for another code."
    )
    return RateLimitedError(message, retry_after=wait)
