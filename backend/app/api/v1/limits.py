"""Rate limits as route dependencies: `@router.post(..., dependencies=[limit(SIGN_IN, by_email)])`."""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, Request, params
from sqlalchemy.orm import Session

from app.api.v1.deps import RequestSettings, SignedIn
from app.db.models import User
from app.db.session import get_db
from app.domain.rate_limits import Caller, Limit
from app.domain.security import normalize_email
from app.services.activity_log import activity_log
from app.services.rate_limits import RateLimiter
from app.services.uow import request_units


def client_address(request: Request, settings: RequestSettings) -> str:
    """The caller's network address: the header the host's proxy writes when one is set, else the connection's."""
    header = settings.app.client_ip_header
    if header and (named := request.headers.get(header, "").strip()):
        return named
    return request.client.host if request.client else "unknown"


ClientAddress = Annotated[str, Depends(client_address)]


def by_address(address: ClientAddress) -> Caller:
    """A caller known only by address."""
    return Caller(address)


async def by_email(request: Request, address: ClientAddress) -> Caller:
    """A caller who names an account in the JSON body's `email`.

    Read loosely: a body that is not valid still counts for the address, and the route then answers 422.
    """
    try:
        body: Any = await request.json()
    except (ValueError, RecursionError):
        body = None
    email = body.get("email") if isinstance(body, dict) else None
    return Caller(address, normalize_email(email) if isinstance(email, str) else None)


def by_user(address: ClientAddress, user: User = SignedIn) -> Caller:
    """The signed-in user."""
    return Caller(address, f"user:{user.id}", user.id)


def get_rate_limiter(settings: RequestSettings, db: Session = Depends(get_db)) -> RateLimiter | None:
    """The limiter on this request's session, or None when limits are switched off (APP_RATE_LIMITS=false)."""
    return RateLimiter(request_units(db, activity_log(db))) if settings.app.rate_limits else None


def limit(rule: Limit, caller_of: Callable[..., Any] = by_address) -> params.Depends:
    """A dependency that counts the request against a limit and answers 429 with Retry-After when it is used up.

    Args:
        rule: The limit; routes given the same one share its counters.
        caller_of: The dependency that says who is calling: by_address, by_email or by_user.
    """

    def check_rate_limit(
        caller: Annotated[Caller, Depends(caller_of)], limiter: Annotated[RateLimiter | None, Depends(get_rate_limiter)]
    ) -> None:
        if limiter is not None:
            limiter.hit(rule, caller)

    dependency: params.Depends = Depends(check_rate_limit)
    return dependency
