"""Routes that exist only when APP_ENV=test, for end-to-end and Postman runs (P1-13).

app/api/registry.py mounts this router only when APP_ENV=test, so elsewhere these paths answer 404 (SEC-AUTHZ-006).
"""

from fastapi import APIRouter

from app.api.v1.deps import RequestSettings
from app.core.errors import NotFoundError
from app.domain.sentences import say
from app.providers.mail import sink_messages

router = APIRouter(prefix="/test", tags=["test"], include_in_schema=False)


@router.get("/mail/latest")
def latest_mail(to: str, settings: RequestSettings) -> dict[str, str]:
    """Return the newest message the mail sink holds for an address (MAIL_SINK=file); 404 when there is none."""
    messages = sink_messages(settings, to)
    if not messages:
        raise NotFoundError(say("missing.message"))
    return messages[-1]
