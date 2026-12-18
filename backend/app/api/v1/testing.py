"""Routes that exist only when APP_ENV=test, for end-to-end and Postman runs (P1-13).

create_app() mounts this router only in the test environment, so elsewhere these paths answer 404 (SEC-AUTHZ-006).
"""

from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.providers.mail import sink_messages

router = APIRouter(prefix="/test", tags=["test"], include_in_schema=False)


@router.get("/mail/latest")
def latest_mail(to: str) -> dict[str, str]:
    """Return the newest message the mail sink holds for an address (MAIL_SINK=file); 404 when there is none."""
    messages = sink_messages(get_settings(), to)
    if not messages:
        raise HTTPException(status_code=404, detail="No message for this address")
    return messages[-1]
