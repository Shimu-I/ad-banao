"""Sign up, sign in, sign out, emailed codes and links, and the signed-in user's profile.

HTTP only: each route calls one method of AuthService (app/services/auth.py) or ProfileService
(app/services/profile.py) and maps the result, including the session cookie.
"""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, File, Query, Request, Response, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse

from app.api.v1.common import UPLOADED_IMAGE, binary_route, read_upload
from app.api.v1.deps import (
    SESSION_COOKIE,
    Auth,
    Profile,
    RequestSettings,
    SignedIn,
    SignupPolicy,
    get_current_session,
)
from app.api.v1.limits import by_email, by_user, limit
from app.core.config import Settings
from app.db.models import User, UserSession
from app.domain.rate_limits import ADMIN_SIGN_IN, EMAIL_CODE, PASSWORD_RESET, SIGN_IN, SIGN_UP
from app.domain.sessions import LIFETIME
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
from app.services import auth as auth_service

router = APIRouter(tags=["auth"])

FORGOT_MESSAGE = "If an account uses this address, we emailed a link to set a new password. It works for 30 minutes."


def link_base(request: Request, settings: RequestSettings) -> str:
    """The address that emailed links start with.

    Online it is the site's own address from the settings. The request's Host header is the sender's to choose, so a
    stranger could make a reset link, with a working token, lead to another site.
    """
    return settings.app.frontend_origin if settings.app.env == "production" else str(request.base_url)


LinkBase = Annotated[str, Depends(link_base)]


def _with_cookie(response: Response, settings: Settings, signed_in: auth_service.SignedIn) -> UserRead:
    """Hand the session token to the browser as an httpOnly cookie and return the account."""
    response.set_cookie(
        SESSION_COOKIE,
        signed_in.token,
        max_age=int(LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.app.env == "production",
        domain=settings.auth.cookie_domain or None,
        path="/",
    )
    return signed_in.account


@router.post(
    "/auth/signup",
    operation_id="sign_up",
    response_model=UserRead,
    status_code=201,
    responses={202: {"model": PendingSignupRead, "description": "Email is set up: a code was sent, no account yet."}},
    dependencies=[limit(SIGN_UP, by_email)],
)
def signup(
    body: SignupRequest, response: Response, settings: RequestSettings, auth: Auth, policy: SignupPolicy
) -> UserRead | JSONResponse:
    """Start a sign-up.

    With email set up on the server, no account is made yet: a 6-digit code is emailed and the answer is 202 with a
    signup_token; the account is created and signed in by POST /auth/signup/verify with the right code. Without email
    set up (local development, most tests) the account is created and signed in at once (201).
    """
    outcome = auth.sign_up(body, policy)
    if isinstance(outcome, PendingSignupRead):
        return JSONResponse(status_code=202, content=outcome.model_dump())
    return _with_cookie(response, settings, outcome)


@router.post(
    "/auth/signup/verify",
    operation_id="verify_sign_up",
    response_model=UserRead,
    status_code=201,
    dependencies=[limit(EMAIL_CODE)],
)
def signup_verify(body: SignupCode, response: Response, settings: RequestSettings, auth: Auth) -> UserRead:
    """Check the emailed code. The right code creates the account (email already confirmed) and signs it in."""
    return _with_cookie(response, settings, auth.confirm_sign_up(body))


@router.post(
    "/auth/signup/resend", operation_id="resend_sign_up_code", status_code=204, dependencies=[limit(EMAIL_CODE)]
)
def signup_resend(body: SignupToken, auth: Auth) -> Response:
    """Email a new code for a sign-up attempt (one a minute, five a day per address). The old code stops working."""
    auth.resend_sign_up_code(body.signup_token)
    return Response(status_code=204)


@router.post("/auth/login", operation_id="sign_in", response_model=UserRead, dependencies=[limit(SIGN_IN, by_email)])
def login(
    body: LoginRequest,
    response: Response,
    settings: RequestSettings,
    auth: Auth,
    presented: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> UserRead:
    """Sign in with email and password and set the session cookie."""
    return _with_cookie(response, settings, auth.sign_in(body, presented))


@router.post(
    "/auth/admin-login",
    operation_id="sign_in_admin",
    response_model=UserRead,
    dependencies=[limit(ADMIN_SIGN_IN, by_email)],
)
def admin_login(
    body: AdminLoginRequest,
    response: Response,
    settings: RequestSettings,
    auth: Auth,
    presented: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> UserRead:
    """Second sign-in for admins: email, password and secret word.

    The three are checked together and one message covers every failure, so nothing reveals which part was wrong
    or whether the email belongs to an admin.
    """
    return _with_cookie(response, settings, auth.admin_sign_in(body, presented))


@router.post("/auth/logout", operation_id="sign_out", status_code=204)
def logout(
    response: Response, settings: RequestSettings, auth: Auth, session: UserSession = Depends(get_current_session)
) -> None:
    """Sign out: delete this session and clear the cookie."""
    auth.sign_out(session.id)
    response.delete_cookie(SESSION_COOKIE, path="/", domain=settings.auth.cookie_domain or None)


@router.get("/users/me", operation_id="get_me", response_model=UserRead)
def read_me(profile: Profile, user: User = SignedIn) -> UserRead:
    """Return the signed-in user's account."""
    return profile.read(user.id)


@router.patch("/users/me", operation_id="update_me", response_model=UserRead)
def update_me(body: UserUpdate, profile: Profile, user: User = SignedIn) -> UserRead:
    """Change the signed-in user's name, business, phone or language."""
    return profile.update(user.id, body)


@router.post("/users/me/avatar", operation_id="upload_avatar", response_model=UserRead)
def upload_avatar(profile: Profile, file: UploadFile = File(...), user: User = SignedIn) -> UserRead:
    """Store a new profile photo for the signed-in user."""
    return profile.upload_photo(user.id, read_upload(file))


@router.get(
    "/users/me/avatar", operation_id="get_avatar", **binary_route(*UPLOADED_IMAGE, description="The profile photo.")
)
def read_avatar(profile: Profile, user: User = SignedIn) -> Response:
    """Return the signed-in user's profile photo."""
    picture = profile.photo(user.id)
    headers = {"Cache-Control": "private, no-cache"}
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)


@router.delete("/users/me/avatar", operation_id="delete_avatar", response_model=UserRead)
def delete_avatar(profile: Profile, user: User = SignedIn) -> UserRead:
    """Remove the signed-in user's profile photo."""
    return profile.remove_photo(user.id)


@router.post("/users/me/password", operation_id="change_password", status_code=204)
def change_password(body: PasswordChange, auth: Auth, session: UserSession = Depends(get_current_session)) -> None:
    """Change the password after checking the current one; other sessions are ended."""
    auth.change_password(session.id, body)


@router.post(
    "/auth/email/send", operation_id="send_email_code", status_code=204, dependencies=[limit(EMAIL_CODE, by_user)]
)
def send_code(base_url: LinkBase, auth: Auth, user: User = SignedIn) -> Response:
    """Email a new confirmation code and link to the signed-in user (one a minute, five a day)."""
    auth.send_email_code(user.id, base_url)
    return Response(status_code=204)


@router.post(
    "/auth/email/verify",
    operation_id="verify_email_code",
    response_model=UserRead,
    dependencies=[limit(EMAIL_CODE, by_user)],
)
def verify_code(body: EmailCode, auth: Auth, user: User = SignedIn) -> UserRead:
    """Check the 6-digit code. After 5 wrong tries, or 10 minutes, the code stops working and a new one is needed."""
    return auth.confirm_email_code(user.id, body.code)


@router.get(
    "/auth/email/verify-link",
    operation_id="verify_email_link",
    status_code=303,
    response_class=RedirectResponse,
    responses={303: {"description": "To the dashboard when confirmed, or to the home page when the link is not valid"}},
)
def verify_link(auth: Auth, token: str = Query(max_length=200)) -> RedirectResponse:
    """Confirm the address from the emailed link (works once, for 30 minutes, without signing in)."""
    page = "/next/dashboard?verified=1" if auth.confirm_email_link(token) else "/next/?email_link=invalid"
    return RedirectResponse(page, status_code=303)


@router.post(
    "/auth/password/forgot",
    operation_id="request_password_reset",
    response_model=MessageRead,
    status_code=202,
    dependencies=[limit(PASSWORD_RESET, by_email)],
)
def forgot_password(body: ForgotPasswordRequest, base_url: LinkBase, auth: Auth) -> MessageRead:
    """Email a reset link when the address has an account. The answer is the same either way, so it leaks nothing."""
    auth.request_password_reset(body.email, base_url)
    return MessageRead(detail=FORGOT_MESSAGE)


@router.post(
    "/auth/password/reset", operation_id="reset_password", status_code=204, dependencies=[limit(PASSWORD_RESET)]
)
def reset_password(body: ResetPasswordRequest, auth: Auth) -> Response:
    """Set a new password from the emailed link, then sign out every browser."""
    auth.reset_password(body)
    return Response(status_code=204)
