"""The counters behind the rate limits (rate_limit_buckets)."""

from datetime import datetime

from sqlalchemy import delete, select, tuple_
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.db.models import RateLimitBucket
from app.repositories.base import Repository


class RateLimitRepository(Repository[RateLimitBucket]):
    """Counts hits per bucket and window."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, RateLimitBucket)

    def hit(self, bucket: str, window_start: datetime) -> int:
        """Count one hit and return the new total. One statement, so parallel hits never lose a count."""
        dialect = postgresql if self.session.get_bind().dialect.name == "postgresql" else sqlite
        statement = (
            dialect.insert(RateLimitBucket)
            .values(bucket=bucket, window_start=window_start, count=1)
            .on_conflict_do_update(
                index_elements=[RateLimitBucket.bucket, RateLimitBucket.window_start],
                set_={"count": RateLimitBucket.count + 1},
            )
            .returning(RateLimitBucket.count)
        )
        return int(self.session.execute(statement).scalar_one())

    def delete_before(self, moment: datetime) -> None:
        """Forget the windows that started before a moment; rows another request is deleting are left to it."""
        key = tuple_(RateLimitBucket.bucket, RateLimitBucket.window_start)
        old = select(RateLimitBucket.bucket, RateLimitBucket.window_start).where(RateLimitBucket.window_start < moment)
        self.session.execute(
            delete(RateLimitBucket).where(key.in_(old.with_for_update(skip_locked=True))),
            execution_options={"synchronize_session": False},
        )
