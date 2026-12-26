"""AdminStatsService: the numbers on the admin dashboard and analytics pages. Days are UTC days."""

from collections import Counter
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, timedelta

from app.domain import events
from app.domain.admin_stats import Span, Work, fill_days, pct_change, previous_range, whole_days
from app.repositories import AdminStatsRepository, UserRepository
from app.schemas.admin import (
    ActivityLevels,
    Analytics,
    Creator,
    DayCount,
    HourCount,
    Overview,
    Stat,
    TopUser,
    UsageCount,
)
from app.schemas.admin_queries import PeriodQuery
from app.services.admin_periods import chosen_days, user_brief
from app.services.uow import UnitOfWork

POWER_ACTIONS = 10  # actions in the period that make an account a "power user"
TOP_LIST = 5  # accounts named in the "top" lists


class AdminStatsService:
    """The admin numbers for one request; it only reads.

    Args:
        units: Opens a unit of work.
    """

    def __init__(self, units: Callable[[], UnitOfWork]) -> None:
        """Keep the request's unit-of-work factory."""
        self._units = units

    def overview(self, query: PeriodQuery) -> Overview:
        """Users, sign-ups, activity and content of a period, each against the period of the same length before it."""
        first, last = chosen_days(query.period, query.start, query.end)
        now, before = whole_days(first, last), whole_days(*previous_range(first, last))
        with self._units() as uow:
            stats = AdminStatsRepository(uow.session)
            joined = stats.joined(now)
            seen = {(user_id, at.date()) for user_id, at in stats.activity(now) if user_id is not None}
            active_per_day = Counter(day for _, day in seen)
            return Overview(
                start=first.isoformat(),
                end=last.isoformat(),
                total_users=_stat(stats.accounts_before(now.end), stats.accounts_before(before.end)),
                new_signups=_stat(len(joined), stats.count_joined(before)),
                active_users=_stat(stats.count_active(now), stats.count_active(before)),
                sign_ins=_stat(stats.count_sign_ins(now), stats.count_sign_ins(before)),
                ads_created=_stat(stats.count_ads(now), stats.count_ads(before)),
                signups_per_day=_per_day(first, last, Counter(at.date() for at in joined.values())),
                active_per_day=_per_day(first, last, active_per_day),
                top_users=_top_users(uow, stats.work_per_user(now)),
            )

    def analytics(self, query: PeriodQuery) -> Analytics:
        """Platform health for a period: accounts, ad creation, engagement levels and when people use the app."""
        first, last = chosen_days(query.period, query.start, query.end)
        span = whole_days(first, last)
        today = datetime.now(UTC).date()
        today_start = whole_days(today, today).start
        with self._units() as uow:
            stats = AdminStatsRepository(uow.session)
            accounts, total_ads, creators = stats.accounts(), stats.count_ads(), stats.count_creators()
            activity = stats.activity(span)
            active = {user_id for user_id, _ in activity if user_id is not None}
            joined = stats.joined(span).keys()
            ad_times = stats.ad_times(span)
            feature_use = stats.feature_use(span)
            by_hour = Counter(at.hour for _, at in activity)
            return Analytics(
                start=first.isoformat(),
                end=last.isoformat(),
                total_users=accounts.total,
                active_accounts=accounts.total - accounts.suspended,
                suspended_accounts=accounts.suspended,
                admins=accounts.admins,
                total_ads=total_ads,
                ads_in_period=len(ad_times),
                creators=creators,
                users_without_ads=max(0, accounts.total - creators),
                avg_ads_per_creator=round(total_ads / creators, 1) if creators else 0.0,
                dau=stats.count_active_since(today_start),
                wau=stats.count_active_since(today_start - timedelta(days=6)),
                mau=stats.count_active_since(today_start - timedelta(days=29)),
                new_active=len(active & joined),
                returning_active=len(active - joined),
                levels=_levels(stats.work_per_user(span).values(), stats.accounts_before(span.end)),
                ads_per_day=_per_day(first, last, Counter(at.date() for at in ad_times)),
                feature_use=[UsageCount(event_type=f, count=feature_use.get(f, 0)) for f in events.FEATURES],
                by_hour=[HourCount(hour=hour, count=by_hour[hour]) for hour in range(24)],
                top_creators=_top_creators(uow, stats, span),
            )


def _stat(current: int, previous: int) -> Stat:
    return Stat(value=current, previous=previous, change_pct=pct_change(current, previous))


def _per_day(first: date, last: date, counts: dict[date, int]) -> list[DayCount]:
    return [DayCount(**day) for day in fill_days(first, last, counts)]


def _top_users(uow: UnitOfWork, work: dict[int, Work]) -> list[TopUser]:
    """The busiest accounts, most sign-ins and actions first."""
    ranked = sorted(work.items(), key=lambda entry: (-entry[1].total, entry[0]))[:TOP_LIST]
    users = UserRepository(uow.session).by_ids(user_id for user_id, _ in ranked)
    return [
        TopUser(user=user_brief(users[user_id]), sign_ins=done.sign_ins, actions=done.actions)
        for user_id, done in ranked
        if user_id in users
    ]


def _top_creators(uow: UnitOfWork, stats: AdminStatsRepository, span: Span) -> list[Creator]:
    top = stats.top_creators(span, TOP_LIST)
    users = UserRepository(uow.session).by_ids(user_id for user_id, _ in top)
    return [Creator(user=user_brief(users[user_id]), ads=ads) for user_id, ads in top if user_id in users]


def _levels(work: Iterable[Work], accounts: int) -> ActivityLevels:
    """Sort every account that existed in the period by what it did in it."""
    actions = [done.actions for done in work]
    return ActivityLevels(
        power=sum(1 for count in actions if count >= POWER_ACTIONS),
        regular=sum(1 for count in actions if 0 < count < POWER_ACTIONS),
        signed_in_only=actions.count(0),
        inactive=max(0, accounts - len(actions)),
    )
