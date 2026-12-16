"""Sign up, sign in, sign out and the signed-in user's profile."""

import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.common import image_error, read_upload
from app.api.v1.deps import SESSION_COOKIE, get_current_session, get_current_user
from app.core.config import get_settings
from app.db import activity
from app.db.models import User, UserSession
from app.db.session import get_db
from app.domain import events
from app.domain.images import CONTENT_TYPES, MIN_SIDE_LOGO, ImageRejected, inspect_image, save_image
from app.domain.roles import (
    ROLE_ADMIN,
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
    LoginRequest,
    PasswordChange,
    SignupRequest,
    UserRead,
    UserUpdate,
)
from app.storage import get_storage

router = APIRouter(tags=["auth"])

SESSION_DAYS = 14
CODE_MINUTES = 10  # how long an emailed code works
RESEND_SECONDS = 60  # wait this long before asking for another code
MAX_CODE_TRIES = 5  # wrong guesses before the code is thrown away

log = logging.getLogger(__name__)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)  # SQLite returns naive datetimes


def _code_hash(user: User, code: str) -> str:
    return hash_token(f"{user.id}:{code}")


def send_email_code(db: Session, user: User) -> bool:
    """Make a new 6-digit code, keep only its hash, and email it. Returns False if it could not be sent."""
    settings = get_settings()
    code = f"{secrets.randbelow(1_000_000):06d}"
    user.email_code_hash = _code_hash(user, code)
    user.email_code_expires_at = datetime.now(UTC) + timedelta(minutes=CODE_MINUTES)
    user.email_code_sent_at = datetime.now(UTC)
    user.email_code_tries = 0
    db.commit()
    try:
        send_mail(
            settings,
            user.email,
            f"{code} is your AdBanao code",
            f"Your AdBanao confirmation code is {code}.\n\nIt works for {CODE_MINUTES} minutes. "
            "If you did not sign up, you can ignore this email.",
        )
    except MailError as exc:
        log.warning("Could not send the confirmation code: %s", exc)
        return False
    return True


def _apply_bootstrap_admin(user: User) -> None:
    """Development and test only: emails in ADMIN_EMAILS become admins."""
    settings = get_settings()
    if user.role != ROLE_ADMIN and is_bootstrap_admin(user.email, settings.admin_emails, settings.app_env):
        user.role = ROLE_ADMIN
    word = bootstrap_secret_word(user.email, settings.admin_emails, settings.app_env)
    if word and user.role == ROLE_ADMIN and not user.admin_secret_hash:
        user.admin_secret_hash = hash_password(word)


def _start_session(db: Session, user: User, response: Response, admin_verified: bool = False) -> None:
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
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=get_settings().app_env == "production",
        domain=get_settings().cookie_domain or None,
        path="/",
    )


@router.post("/auth/signup", response_model=UserRead, status_code=201)
def signup(body: SignupRequest, response: Response, db: Session = Depends(get_db)) -> User:
    """Create an account, sign it in and send the email verification code when mail is set up."""
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        display_name=body.display_name,
        business_name=body.business_name,
    )
    _apply_bootstrap_admin(user)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # two sign-ups with the same email at the same moment
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from None
    activity.record(db, events.SIGNUP, user.id)
    if get_settings().email_enabled:
        send_email_code(db, user)  # if it fails the person can press "Send again"
    _start_session(db, user, response)
    return user


@router.post("/auth/login", response_model=UserRead)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)) -> User:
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
    _apply_bootstrap_admin(user)
    activity.record(db, events.LOGIN, user.id)
    _start_session(db, user, response)
    return user


@router.post("/auth/admin-login", response_model=UserRead)
def admin_login(body: AdminLoginRequest, response: Response, db: Session = Depends(get_db)) -> User:
    """Second sign-in for admins: email, password and secret word.

    The three are checked together and one message covers every failure, so nothing reveals which part was wrong
    or whether the email belongs to an admin.
    """
    user = db.scalar(select(User).where(User.email == body.email))
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is not None and password_ok:
        _apply_bootstrap_admin(user)  # development and test only
    secret_hash = user.admin_secret_hash if user and user.admin_secret_hash else None
    secret_ok = verify_password(body.secret_word.strip(), secret_hash or DUMMY_HASH)
    allowed = bool(user and password_ok and secret_ok and secret_hash and user.role == ROLE_ADMIN)
    if not allowed or user is None:
        activity.record(db, events.ADMIN_LOGIN_FAILED, user.id if user else None)
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email, password or secret word.")
    if not user.is_active:
        activity.record(db, events.LOGIN_BLOCKED, user.id)
        db.commit()
        raise HTTPException(status_code=403, detail="This account has been suspended. Contact support.")
    activity.record(db, events.ADMIN_LOGIN, user.id)
    _start_session(db, user, response, admin_verified=True)
    return user


@router.post("/auth/logout", status_code=204)
def logout(
    response: Response,
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> None:
    """Sign out: delete this session and clear the cookie."""
    activity.record(db, events.LOGOUT, session.user_id)
    db.delete(session)
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/", domain=get_settings().cookie_domain or None)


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
    user.avatar_path = save_image(data, info, get_storage(), "avatars")
    activity.record(db, events.PROFILE_UPDATED, user.id, detail="photo")
    db.commit()
    return user


@router.get("/users/me/avatar")
def read_avatar(user: User = Depends(get_current_user)) -> Response:
    """Return the signed-in user's profile photo."""
    key = user.avatar_path
    data = get_storage().get(key) if key else None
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
def send_code(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    """Email a new confirmation code to the signed-in user (at most one a minute)."""
    if not get_settings().email_enabled:
        raise HTTPException(status_code=503, detail="Email is not set up on this server yet.")
    if user.email_verified_at is not None:
        raise HTTPException(status_code=409, detail="This email is already confirmed.")
    if user.email_code_sent_at is not None:
        wait = RESEND_SECONDS - (datetime.now(UTC) - _aware(user.email_code_sent_at)).total_seconds()
        if wait > 0:
            raise HTTPException(
                status_code=429, detail=f"Please wait {int(wait) + 1} seconds before asking for another code."
            )
    if not send_email_code(db, user):
        raise HTTPException(status_code=502, detail="We could not send the email. Try again in a minute.")
    return Response(status_code=204)


@router.post("/auth/email/verify", response_model=UserRead)
def verify_code(body: EmailCode, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    """Check the 6-digit code. After 5 wrong tries, or 10 minutes, the code stops working and a new one is needed."""
    if user.email_verified_at is not None:
        return user
    expires = user.email_code_expires_at
    if not user.email_code_hash or expires is None or _aware(expires) <= datetime.now(UTC):
        raise HTTPException(status_code=400, detail="This code has expired. Ask for a new one.")
    if user.email_code_tries >= MAX_CODE_TRIES:
        raise HTTPException(status_code=429, detail="Too many wrong tries. Ask for a new code.")
    if not hmac.compare_digest(user.email_code_hash, _code_hash(user, body.code)):
        user.email_code_tries += 1
        db.commit()
        raise HTTPException(status_code=400, detail="That code is not right.")
    user.email_verified_at = datetime.now(UTC)
    user.email_code_hash = user.email_code_expires_at = None
    activity.record(db, events.EMAIL_VERIFIED, user.id)
    db.commit()
    db.refresh(user)
    return user
