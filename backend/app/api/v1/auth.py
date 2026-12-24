"""Sign up, sign in, sign out and the signed-in user's profile."""

import logging
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Cookie, Depends, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.common import UPLOADED_IMAGE, binary_route, image_error, read_upload
from app.api.v1.deps import (
    SESSION_COOKIE,
    FileStorage,
    RequestSettings,
    get_current_session,
    get_current_user,
    get_email_policy,
)
from app.core.config import Settings
from app.db import activity
from app.db.models import User, UserSession
from app.db.session import get_db
from app.domain import email_policy, events, mail_templates
from app.domain import one_time_codes as otc
from app.domain.catalog import Role
from app.domain.images import CONTENT_TYPES, MIN_SIDE_LOGO, ImageRejected, inspect_image, save_image
from app.domain.roles import (
    bootstrap_secret_word,
    is_bootstrap_admin,
)
from app.domain.security import (
    DUMMY_HASH,
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)
from app.providers.mail import MailError, send_mail
from app.schemas.auth import (
    AdminLoginRequest,
    EmailCode,
    ForgotPasswordRequest,
    LoginRequest,
    MessageRead,
    PasswordChange,
    PendingSignupRead,
    ResetPasswordRequest,
    SignupCode,
    SignupRequest,
    SignupToken,
    UserRead,
    UserUpdate,
)
from app.services import notifications as notes
from app.services import one_time_links, pending_signups

router = APIRouter(tags=["auth"])

SESSION_DAYS = 14
CODE_MINUTES = otc.CODE_MINUTES  # how long an emailed code works
FORGOT_MESSAGE = "If an account uses this address, we emailed a link to set a new password. It works for 30 minutes."

log = logging.getLogger(__name__)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)  # SQLite returns naive datetimes


def _code_hash(user: User, code: str) -> str:
    return hash_token(f"{user.id}:{code}")


def send_email_code(db: Session, settings: Settings, user: User, base_url: str) -> bool:
    """Email a new 6-digit code and a one-time link; keep only their hashes. False if the email could not be sent."""
    now = datetime.now(UTC)
    code = otc.new_code()
    user.email_code_hash = _code_hash(user, code)
    user.email_code_expires_at = now + timedelta(minutes=CODE_MINUTES)
    user.email_code_sent_at = now
    user.email_code_tries = 0
    token = one_time_links.issue_link(db, user, otc.EMAIL_VERIFY, now)
    db.commit()
    link = f"{base_url.rstrip('/')}/api/v1/auth/email/verify-link?token={token}"
    try:
        send_mail(
            settings,
            user.email,
            f"{code} is your AdBanao code",
            f"Your AdBanao confirmation code is {code}.\n\nIt works for {CODE_MINUTES} minutes. "
            f"Or open this link to confirm (it works once, for {otc.LINK_MINUTES} minutes):\n{link}\n\n"
            "If you did not sign up, you can ignore this email.",
        )
    except MailError as exc:
        log.warning("Could not send the confirmation code: %s", exc)
        return False
    activity.record(db, events.EMAIL_CODE_SENT, user.id)
    db.commit()
    return True


def _apply_bootstrap_admin(settings: Settings, user: User) -> None:
    """Development and test only: emails in ADMIN_EMAILS become admins."""
    if user.role != Role.ADMIN and is_bootstrap_admin(user.email, settings.auth.admin_emails, settings.app.env):
        user.role = Role.ADMIN
    word = bootstrap_secret_word(user.email, settings.auth.admin_emails, settings.app.env)
    if word and user.role == Role.ADMIN and not user.admin_secret_hash:
        user.admin_secret_hash = hash_password(word)


def _start_session(db: Session, user: User, *, admin_verified: bool = False, presented: str | None = None) -> str:
    """Issue a fresh session token and end the one the browser presented, so a planted cookie never becomes valid.

    Returns the new token, for _set_session_cookie.
    """
    if presented:
        db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(presented)))
    token = new_session_token()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=SESSION_DAYS),
            admin_verified=admin_verified,
        )
    )
    db.commit()
    return token


def _set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    """Hand the session token to the browser as an httpOnly cookie."""
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.app.env == "production",
        domain=settings.auth.cookie_domain or None,
        path="/",
    )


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


def _email_refused(verdict: email_policy.EmailVerdict) -> HTTPException:
    code, message = _EMAIL_REFUSALS[verdict.reason or email_policy.INVALID_SYNTAX]
    return HTTPException(status_code=422, detail={"code": code, "message": message, "suggestion": verdict.suggestion})


def _wait_refused(db: Session, email: str, now: datetime) -> HTTPException | None:
    wait = pending_signups.wait_seconds(db, email, now)
    if not wait:
        return None
    message = (
        "You asked for five codes today. Try again tomorrow."
        if wait > otc.RESEND_SECONDS
        else f"Please wait {wait} seconds before asking for another code."
    )
    return HTTPException(status_code=429, detail=message, headers={"Retry-After": str(wait)})


def _send_signup_code(db: Session, settings: Settings, email: str, code: str) -> bool:
    subject, text, html = mail_templates.signup_code_email(code, CODE_MINUTES)
    try:
        send_mail(settings, email, subject, text, html)
    except MailError as exc:
        log.warning("Could not send the sign-up code: %s", exc)
        return False
    activity.record(db, events.EMAIL_CODE_SENT, None, detail="sign-up")
    return True


def _create_account(
    db: Session, settings: Settings, response: Response, details: pending_signups.Details, *, verified: bool
) -> User:
    """Add the account, record the sign-up and sign it in. 409 when the email was taken in the meantime."""
    user = User(
        email=details.email,
        password_hash=details.password_hash,
        display_name=details.display_name,
        business_name=details.business_name,
        email_verified_at=datetime.now(UTC) if verified else None,
    )
    _apply_bootstrap_admin(settings, user)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # two sign-ups with the same email at the same moment
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from None
    activity.record(db, events.SIGNUP, user.id)
    notes.notify_admins(db, "New sign-up", f"{user.display_name} ({user.email}) just joined.", notes.KIND_SIGNUP)
    if verified:
        activity.record(db, events.EMAIL_VERIFIED, user.id)
    _set_session_cookie(response, settings, _start_session(db, user))
    return user


@router.post(
    "/auth/signup",
    response_model=UserRead,
    status_code=201,
    responses={202: {"model": PendingSignupRead, "description": "Email is set up: a code was sent, no account yet."}},
)
def signup(
    body: SignupRequest,
    response: Response,
    settings: RequestSettings,
    db: Session = Depends(get_db),
    policy: email_policy.EmailPolicy = Depends(get_email_policy),
) -> User | JSONResponse:
    """Start a sign-up.

    With email set up on the server, no account is made yet: a 6-digit code is emailed and the answer is 202 with a
    signup_token; the account is created and signed in by POST /auth/signup/verify with the right code. Without email
    set up (local development, most tests) the account is created and signed in at once (201).
    """
    verdict = policy.check(body.email, typo_confirmed=body.confirm_email_domain)
    if not verdict.accepted:
        raise _email_refused(verdict)
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    details = pending_signups.Details(body.email, hash_password(body.password), body.display_name, body.business_name)
    if not settings.email_enabled:
        return _create_account(db, settings, response, details, verified=False)
    now = datetime.now(UTC)
    pending_signups.forget_old(db, now)
    refused = _wait_refused(db, body.email, now)
    if refused:
        db.commit()
        raise refused
    issued = pending_signups.start(db, details, now)
    db.commit()
    if not _send_signup_code(db, settings, body.email, issued.code):
        db.delete(issued.row)
        db.commit()
        raise HTTPException(status_code=502, detail="We could not send the email. Try again in a minute.")
    db.commit()
    answer = PendingSignupRead(
        email=body.email, signup_token=issued.token, code_minutes=CODE_MINUTES, resend_after=otc.RESEND_SECONDS
    )
    return JSONResponse(status_code=202, content=answer.model_dump())


_SIGNUP_GONE = "This sign-up has expired. Fill in the form again."


@router.post("/auth/signup/verify", response_model=UserRead, status_code=201)
def signup_verify(
    body: SignupCode, response: Response, settings: RequestSettings, db: Session = Depends(get_db)
) -> User:
    """Check the emailed code. The right code creates the account (email already confirmed) and signs it in."""
    now = datetime.now(UTC)
    row = pending_signups.find(db, body.signup_token, now)
    if row is None:
        raise HTTPException(status_code=404, detail=_SIGNUP_GONE)
    before = row.attempts
    result = pending_signups.check(row, body.code, now)
    if result.status is otc.CodeStatus.EXPIRED:
        raise HTTPException(status_code=400, detail="This code has expired. Ask for a new one.")
    if result.status is otc.CodeStatus.LOCKED and before >= otc.MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Too many wrong tries. Ask for a new code.")
    if not result.accepted:
        row.attempts = result.attempts
        db.commit()
        raise HTTPException(status_code=400, detail="That code is not right.")
    details = pending_signups.details(row)
    pending_signups.finish(db, details.email)
    db.commit()
    if db.scalar(select(User).where(User.email == details.email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    return _create_account(db, settings, response, details, verified=True)


@router.post("/auth/signup/resend", status_code=204)
def signup_resend(body: SignupToken, settings: RequestSettings, db: Session = Depends(get_db)) -> Response:
    """Email a new code for a sign-up attempt (one a minute, five a day per address). The old code stops working."""
    now = datetime.now(UTC)
    row = pending_signups.find(db, body.signup_token, now)
    if row is None:
        raise HTTPException(status_code=404, detail=_SIGNUP_GONE)
    refused = _wait_refused(db, row.email, now)
    if refused:
        raise refused
    code = pending_signups.new_code(row, now)
    db.commit()
    if not _send_signup_code(db, settings, row.email, code):
        raise HTTPException(status_code=502, detail="We could not send the email. Try again in a minute.")
    db.commit()
    return Response(status_code=204)


@router.post("/auth/login", response_model=UserRead)
def login(
    body: LoginRequest,
    response: Response,
    settings: RequestSettings,
    db: Session = Depends(get_db),
    presented: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> User:
    """Sign in with email and password and set the session cookie."""
    user = db.scalar(select(User).where(User.email == body.email))
    # Always run one password check so timing does not reveal which emails exist.
    ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not ok:
        # Logged without the typed email, so the log never stores strangers' addresses.
        activity.record(db, events.LOGIN_FAILED, user.id if user else None)
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if not user.is_active:
        # Only said after a correct password, so this does not reveal which emails exist.
        activity.record(db, events.LOGIN_BLOCKED, user.id)
        db.commit()
        raise HTTPException(status_code=403, detail="This account has been suspended. Contact support.")
    _apply_bootstrap_admin(settings, user)
    activity.record(db, events.LOGIN, user.id)
    _set_session_cookie(response, settings, _start_session(db, user, presented=presented))
    return user


@router.post("/auth/admin-login", response_model=UserRead)
def admin_login(
    body: AdminLoginRequest,
    response: Response,
    settings: RequestSettings,
    db: Session = Depends(get_db),
    presented: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> User:
    """Second sign-in for admins: email, password and secret word.

    The three are checked together and one message covers every failure, so nothing reveals which part was wrong
    or whether the email belongs to an admin.
    """
    user = db.scalar(select(User).where(User.email == body.email))
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is not None and password_ok:
        _apply_bootstrap_admin(settings, user)  # development and test only
    secret_hash = user.admin_secret_hash if user and user.admin_secret_hash else None
    secret_ok = verify_password(body.secret_word.strip(), secret_hash or DUMMY_HASH)
    allowed = bool(user and password_ok and secret_ok and secret_hash and user.role == Role.ADMIN)
    if not allowed or user is None:
        activity.record(db, events.ADMIN_LOGIN_FAILED, user.id if user else None)
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email, password or secret word.")
    if not user.is_active:
        activity.record(db, events.LOGIN_BLOCKED, user.id)
        db.commit()
        raise HTTPException(status_code=403, detail="This account has been suspended. Contact support.")
    activity.record(db, events.ADMIN_LOGIN, user.id)
    token = _start_session(db, user, admin_verified=True, presented=presented)
    _set_session_cookie(response, settings, token)
    return user


@router.post("/auth/logout", status_code=204)
def logout(
    response: Response,
    settings: RequestSettings,
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> None:
    """Sign out: delete this session and clear the cookie."""
    activity.record(db, events.LOGOUT, session.user_id)
    db.delete(session)
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/", domain=settings.auth.cookie_domain or None)


@router.get("/users/me", response_model=UserRead)
def read_me(user: User = Depends(get_current_user)) -> User:
    """Return the signed-in user's account."""
    return user


@router.patch("/users/me", response_model=UserRead)
def update_me(
    body: UserUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Change the signed-in user's name, business, phone or language."""
    changed = []
    for field, value in body.model_dump(exclude_unset=True).items():
        if field in ("display_name", "language") and value is None:
            continue  # these cannot be cleared
        if getattr(user, field) != value:
            changed.append(field)
        setattr(user, field, value)
    if changed:
        activity.record(db, events.PROFILE_UPDATED, user.id, detail=", ".join(changed))
    db.commit()
    return user


AVATAR_MAX_BYTES = 3 * 1024 * 1024  # the page sends a small cropped square, so this is generous


@router.post("/users/me/avatar", response_model=UserRead)
def upload_avatar(
    storage: FileStorage,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Store a new profile photo for the signed-in user."""
    data = read_upload(file)
    try:
        info = inspect_image(data, min_side=MIN_SIDE_LOGO, max_bytes=AVATAR_MAX_BYTES)
    except ImageRejected as exc:
        raise image_error(exc) from exc
    user.avatar_path = save_image(data, info, storage, "avatars")
    activity.record(db, events.PROFILE_UPDATED, user.id, detail="photo")
    db.commit()
    return user


@router.get("/users/me/avatar", **binary_route(*UPLOADED_IMAGE, description="The profile photo."))
def read_avatar(storage: FileStorage, user: User = Depends(get_current_user)) -> Response:
    """Return the signed-in user's profile photo."""
    key = user.avatar_path
    data = storage.get(key) if key else None
    if key is None or data is None:
        raise HTTPException(status_code=404, detail="No profile photo")
    media_type = CONTENT_TYPES.get("." + key.rsplit(".", 1)[-1], "application/octet-stream")
    return Response(content=data, media_type=media_type, headers={"Cache-Control": "private, no-cache"})


@router.delete("/users/me/avatar", response_model=UserRead)
def delete_avatar(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    """Remove the signed-in user's profile photo."""
    if user.avatar_path is not None:
        user.avatar_path = None  # the file may be shared by hash with another upload, so it is left in storage
        activity.record(db, events.PROFILE_UPDATED, user.id, detail="photo removed")
        db.commit()
    return user


@router.post("/users/me/password", status_code=204)
def change_password(
    body: PasswordChange,
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> None:
    """Change the password after checking the current one; other sessions are ended."""
    user = session.user
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = hash_password(body.new_password)
    # Sign out every other browser; keep this one.
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.id != session.id))
    activity.record(db, events.PASSWORD_CHANGED, user.id)
    db.commit()


@router.post("/auth/email/send", status_code=204)
def send_code(
    request: Request,
    settings: RequestSettings,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Email a new confirmation code and link to the signed-in user (one a minute, five a day)."""
    if not settings.email_enabled:
        raise HTTPException(status_code=503, detail="Email is not set up on this server yet.")
    if user.email_verified_at is not None:
        raise HTTPException(status_code=409, detail="This email is already confirmed.")
    now = datetime.now(UTC)
    sent_today, first_today, _ = one_time_links.sends_in_last_day(db, user.id, otc.EMAIL_VERIFY, now)
    wait = otc.resend_wait_seconds(
        last_sent_at=user.email_code_sent_at, sent_today=sent_today, now=now, first_sent_today_at=first_today
    )
    if wait:
        message = (
            "You asked for five codes today. Try again tomorrow."
            if sent_today >= otc.DAILY_SENDS
            else f"Please wait {wait} seconds before asking for another code."
        )
        raise HTTPException(status_code=429, detail=message, headers={"Retry-After": str(wait)})
    if not send_email_code(db, settings, user, str(request.base_url)):
        raise HTTPException(status_code=502, detail="We could not send the email. Try again in a minute.")
    return Response(status_code=204)


@router.post("/auth/email/verify", response_model=UserRead)
def verify_code(body: EmailCode, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    """Check the 6-digit code. After 5 wrong tries, or 10 minutes, the code stops working and a new one is needed."""
    if user.email_verified_at is not None:
        raise HTTPException(status_code=400, detail="This email is already confirmed.")
    before = user.email_code_tries
    # The stored hash covers "<user id>:<code>", so a code is only valid for the account it was sent to.
    result = otc.check_code(
        f"{user.id}:{body.code}", user.email_code_hash, expires_at=user.email_code_expires_at, attempts=before,
        now=datetime.now(UTC),
    )  # fmt: skip
    if result.status is otc.CodeStatus.EXPIRED:
        raise HTTPException(status_code=400, detail="This code has expired. Ask for a new one.")
    if result.status is otc.CodeStatus.LOCKED and before >= otc.MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Too many wrong tries. Ask for a new code.")
    if not result.accepted:
        user.email_code_tries = result.attempts
        db.commit()
        raise HTTPException(status_code=400, detail="That code is not right.")
    _mark_verified(db, user)
    db.commit()
    db.refresh(user)
    return user


def _mark_verified(db: Session, user: User) -> None:
    user.email_verified_at = datetime.now(UTC)
    user.email_code_hash = user.email_code_expires_at = None
    one_time_links.invalidate_open_links(db, user.id, otc.EMAIL_VERIFY, datetime.now(UTC))
    activity.record(db, events.EMAIL_VERIFIED, user.id)


@router.get(
    "/auth/email/verify-link",
    status_code=303,
    response_class=RedirectResponse,
    responses={303: {"description": "To the dashboard when confirmed, or to the home page when the link is not valid"}},
)
def verify_link(token: str = Query(max_length=200), db: Session = Depends(get_db)) -> RedirectResponse:
    """Confirm the address from the emailed link (works once, for 30 minutes, without signing in)."""
    row = one_time_links.find_link(db, token, otc.EMAIL_VERIFY)
    now = datetime.now(UTC)
    if (
        row is None
        or otc.link_status(expires_at=row.expires_at, used_at=row.used_at, now=now) is not otc.CodeStatus.VALID
    ):
        return RedirectResponse("/next/?email_link=invalid", status_code=303)
    user = db.get(User, row.user_id)
    row.used_at = now
    if user is not None and user.email_verified_at is None:
        _mark_verified(db, user)
    db.commit()
    return RedirectResponse("/next/dashboard?verified=1", status_code=303)


@router.post("/auth/password/forgot", response_model=MessageRead, status_code=202)
def forgot_password(
    body: ForgotPasswordRequest, request: Request, settings: RequestSettings, db: Session = Depends(get_db)
) -> MessageRead:
    """Email a reset link when the address has an account. The answer is the same either way, so it leaks nothing."""
    user = db.scalar(select(User).where(User.email == body.email))
    if user is not None and user.is_active and settings.email_enabled:
        now = datetime.now(UTC)
        sent_today, first_today, last = one_time_links.sends_in_last_day(db, user.id, otc.RESET_LINK, now)
        wait = otc.resend_wait_seconds(
            last_sent_at=last, sent_today=sent_today, now=now, first_sent_today_at=first_today
        )
        if not wait:
            one_time_links.invalidate_open_links(db, user.id, otc.RESET_LINK, now)
            token = one_time_links.issue_link(db, user, otc.RESET_LINK, now)
            activity.record(db, events.PASSWORD_RESET_REQUESTED, user.id)
            db.commit()
            link = f"{str(request.base_url).rstrip('/')}/next/reset?token={token}"
            try:
                subject, text, html = mail_templates.password_reset_email(link, otc.LINK_MINUTES)
                send_mail(settings, user.email, subject, text, html)
            except MailError as exc:
                log.warning("Could not send the reset link: %s", exc)
    return MessageRead(detail=FORGOT_MESSAGE)


@router.post("/auth/password/reset", status_code=204)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)) -> Response:
    """Set a new password from the emailed link, then sign out every browser."""
    row = one_time_links.find_link(db, body.token, otc.RESET_LINK)
    now = datetime.now(UTC)
    if (
        row is None
        or otc.link_status(expires_at=row.expires_at, used_at=row.used_at, now=now) is not otc.CodeStatus.VALID
    ):
        raise HTTPException(
            status_code=400, detail="This reset link has expired or was already used. Ask for a new one."
        )
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=400, detail="This reset link has expired or was already used. Ask for a new one."
        )
    row.used_at = now
    user.password_hash = hash_password(body.new_password)
    if user.email_verified_at is None:
        _mark_verified(db, user)  # opening the emailed link proves the person reads this mailbox
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    activity.record(db, events.PASSWORD_RESET, user.id)
    db.commit()
    return Response(status_code=204)
