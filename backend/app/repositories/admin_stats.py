"""The read model behind the admin dashboard and analytics: counts over every account, never one owner's data.

Moments come back from here in UTC, whatever the database returned.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.db.models import ActivityEvent, Ad, Brand, Product, User
from app.domain import events
from app.domain.admin_stats import Span, Work, as_utc
from app.domain.catalog import AccountStatus, Role


@dataclass(frozen=True)
class AccountTotals:
    """How many accounts there are, and how many of them are suspended or admins."""

    total: int
    suspended: int
    admins: int


class AdminStatsRepository:
    """Aggregate queries for the numbers admins see."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        self.session = session

    # --- accounts ------------------------------------------------------------------------------------------------

    def accounts(self) -> AccountTotals:
        """Accounts as they are now."""
        return AccountTotals(
            total=self._count(select(func.count(User.id))),
            suspended=self._count(select(func.count(User.id)).where(User.status == AccountStatus.SUSPENDED)),
            admins=self._count(select(func.count(User.id)).where(User.role == Role.ADMIN)),
        )

    def accounts_before(self, moment: datetime) -> int:
        """How many accounts had joined before a moment."""
        return self._count(select(func.count(User.id)).where(User.created_at < moment))

    def joined(self, span: Span) -> dict[int, datetime]:
        """The accounts that joined in the span, and when."""
        rows = self.session.execute(select(User.id, User.created_at).where(*_within(User.created_at, span)))
        return {user_id: as_utc(created) for user_id, created in rows}

    def count_joined(self, span: Span) -> int:
        """How many accounts joined in the span."""
        return self._count(select(func.count(User.id)).where(*_within(User.created_at, span)))

    # --- activity ------------------------------------------------------------------------------------------------

    def count_active(self, span: Span) -> int:
        """How many different people used the product in the span."""
        people = func.count(func.distinct(ActivityEvent.user_id))
        return self._count(select(people).where(*_used_product(), *_within(ActivityEvent.created_at, span)))

    def count_active_since(self, moment: datetime) -> int:
        """How many different people have used the product since a moment."""
        people = func.count(func.distinct(ActivityEvent.user_id))
        return self._count(select(people).where(*_used_product(), ActivityEvent.created_at >= moment))

    def count_sign_ins(self, span: Span) -> int:
        """How many sign-ins there were in the span."""
        return self._count(
            select(func.count(ActivityEvent.id)).where(
                ActivityEvent.event_type == events.LOGIN, *_within(ActivityEvent.created_at, span)
            )
        )

    def activity(self, span: Span) -> list[tuple[int | None, datetime]]:
        """Who used the product and when, one entry per event; the person is None once their account is gone."""
        rows = self.session.execute(
            select(ActivityEvent.user_id, ActivityEvent.created_at).where(
                ActivityEvent.event_type.in_(events.USER_ACTIVITY), *_within(ActivityEvent.created_at, span)
            )
        )
        return [(user_id, as_utc(created)) for user_id, created in rows]

    def work_per_user(self, span: Span) -> dict[int, Work]:
        """Sign-ins and actions of every account that did either in the span."""
        rows = self.session.execute(
            select(ActivityEvent.user_id, ActivityEvent.event_type, func.count(ActivityEvent.id))
            .where(
                ActivityEvent.user_id.is_not(None),
                ActivityEvent.event_type.in_((events.LOGIN, *events.ACTIONS)),
                *_within(ActivityEvent.created_at, span),
            )
            .group_by(ActivityEvent.user_id, ActivityEvent.event_type)
        )
        work: dict[int, Work] = {}
        for user_id, event_type, count in rows:
            if user_id is None:  # the query already skips rows without a user
                continue
            is_sign_in = event_type == events.LOGIN
            work[user_id] = work.get(user_id, Work()).plus(
                sign_ins=count if is_sign_in else 0, actions=0 if is_sign_in else count
            )
        return work

    def feature_use(self, span: Span) -> dict[str, int]:
        """How often each product feature was used in the span; unused ones are left out."""
        return self._feature_counts(_within(ActivityEvent.created_at, span))

    def feature_use_by(self, user_id: int) -> dict[str, int]:
        """How often one account used each product feature, ever; unused ones are left out."""
        return self._feature_counts([ActivityEvent.user_id == user_id])

    # --- ads -----------------------------------------------------------------------------------------------------

    def count_ads(self, span: Span | None = None) -> int:
        """How many ads were made in the span, or ever."""
        stmt = select(func.count(Ad.id))
        return self._count(stmt if span is None else stmt.where(*_within(Ad.created_at, span)))

    def ad_times(self, span: Span) -> list[datetime]:
        """When each ad of the span was made."""
        return [as_utc(at) for at in self.session.scalars(select(Ad.created_at).where(*_within(Ad.created_at, span)))]

    def count_creators(self) -> int:
        """How many accounts have made at least one ad."""
        return self._count(
            select(func.count(func.distinct(Brand.user_id)))
            .join(Product, Product.brand_id == Brand.id)
            .join(Ad, Ad.product_id == Product.id)
        )

    def top_creators(self, span: Span, limit: int) -> list[tuple[int, int]]:
        """The accounts that made the most ads in the span, with how many."""
        made = func.count(Ad.id)
        rows = self.session.execute(
            select(Brand.user_id, made)
            .join(Product, Product.brand_id == Brand.id)
            .join(Ad, Ad.product_id == Product.id)
            .where(*_within(Ad.created_at, span))
            .group_by(Brand.user_id)
            .order_by(made.desc(), Brand.user_id)
            .limit(limit)
        )
        return [(user_id, int(count)) for user_id, count in rows]

    # --- helpers -------------------------------------------------------------------------------------------------

    def _count(self, stmt: Select[Any]) -> int:
        return int(self.session.scalar(stmt) or 0)

    def _feature_counts(self, conditions: Iterable[ColumnElement[bool]]) -> dict[str, int]:
        rows = self.session.execute(
            select(ActivityEvent.event_type, func.count(ActivityEvent.id))
            .where(ActivityEvent.event_type.in_(events.FEATURES), *conditions)
            .group_by(ActivityEvent.event_type)
        )
        return {event_type: int(count) for event_type, count in rows}


def _within(column: InstrumentedAttribute[datetime], span: Span) -> list[ColumnElement[bool]]:
    return [column >= span.start, column < span.end]


def _used_product() -> list[ColumnElement[bool]]:
    return [ActivityEvent.event_type.in_(events.USER_ACTIVITY), ActivityEvent.user_id.is_not(None)]
