"""The day ranges and small shapes that the admin services share."""

from datetime import UTC, date, datetime

from app.core.errors import ValidationFailedError
from app.db.models import User
from app.domain.admin_stats import RangeError, resolve_range
from app.domain.roles import is_demo_email
from app.schemas.admin import UserBrief


def chosen_days(period: str, start: date | None, end: date | None) -> tuple[date, date]:
    """The first and last UTC day of a period.

    Raises:
        ValidationFailedError: A custom period is incomplete, backwards or too long.
    """
    try:
        return resolve_range(period, datetime.now(UTC).date(), start, end)
    except RangeError as exc:
        raise ValidationFailedError(exc.message) from None


def user_brief(user: User) -> UserBrief:
    """An account as the admin lists name it."""
    return UserBrief(id=user.id, display_name=user.display_name, email=user.email, is_demo=is_demo_email(user.email))
