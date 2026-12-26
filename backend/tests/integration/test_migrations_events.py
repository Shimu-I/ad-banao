"""The P3-10 revisions (0049, 0050): the old activity log is copied, and new lines go back on a downgrade."""

import pytest
from sqlalchemy import inspect, select, text

from alembic import command
from app.db.models import AuditEvent
from app.db.session import make_engine, make_sessionmaker
from tests.integration.test_migrations import LAST_WITH_OLD_COLUMNS, _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0048"
DAY = "2026-01-01 00:00:00.000000"
OLD = "select id, user_id, actor_id, event_type, detail, created_at from activity_events order by id"
# user, actor, event, detail
LINES = (
    (1, None, "login", None),
    (1, None, "brand_created", 'Rina\'s "shop"'),
    (1, 2, "admin_suspended", "spam"),
    (2, None, "admin_role_changed", "from server settings"),
    (None, 2, "admin_notified", "everyone: hi"),
    (None, None, "login_failed", None),
    (2, None, "backup_downloaded", None),
    (3, None, "ad_created", "Oil"),
    (2, None, "admin_login", None),
)


def _people(conn):
    """Rina has one workspace; the boss has none; Karim belongs to two, so his lines do not say which."""
    for name in ("rina", "boss", "karim"):
        conn.execute(
            text(
                "insert into users (email, display_name, language, created_at, updated_at) "
                "values (:email, :name, 'en', :day, :day)"
            ),
            {"email": f"{name}@example.com", "name": name, "day": DAY},
        )
    for slug in ("one", "two"):
        conn.execute(
            text(
                "insert into workspaces (name, slug, default_locale, created_at, updated_at) "
                "values (:slug, :slug, 'en', :day, :day)"
            ),
            {"slug": slug, "day": DAY},
        )
    for workspace, user in ((1, 1), (1, 3), (2, 3)):
        conn.execute(
            text(
                "insert into workspace_members (workspace_id, user_id, role, joined_at) "
                "values (:workspace, :user, 'editor', :day)"
            ),
            {"workspace": workspace, "user": user, "day": DAY},
        )


def _line(conn, user, actor, event, detail):
    conn.execute(
        text(
            "insert into activity_events (user_id, actor_id, event_type, detail, created_at) "
            "values (:user, :actor, :event, :detail, :day)"
        ),
        {"user": user, "actor": actor, "event": event, "detail": detail, "day": DAY},
    )


def _old(engine):
    with engine.connect() as conn:
        return [tuple(map(str, row)) for row in conn.execute(text(OLD))]


@pytest.mark.tc("IT-DB-003")
def test_old_lines_are_copied_and_new_ones_go_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _people(conn)
        for line in LINES:
            _line(conn, *line)
    before = _old(engine)

    command.upgrade(config, LAST_WITH_OLD_COLUMNS)

    with make_sessionmaker(engine)() as session:
        people = dict(session.execute(text("select public_id, id from users")).all())
        people = {str(key).replace("-", ""): value for key, value in people.items()}
        lines = session.scalars(select(AuditEvent).order_by(AuditEvent.id)).all()
        found = [
            (
                line.action,
                line.actor_user_id,
                line.workspace_id,
                line.subject_public_id and people[line.subject_public_id.hex],
                line.detail,
            )
            for line in lines
        ]
        assert found == [
            ("login", 1, None, 1, None),
            ("brand_created", 1, 1, None, 'Rina\'s "shop"'),
            ("admin_suspended", 2, None, 1, "spam"),
            ("admin_role_changed", None, None, 2, "from server settings"),
            ("admin_notified", 2, None, None, "everyone: hi"),
            ("login_failed", None, None, None, None),
            ("backup_downloaded", 2, None, 2, None),
            ("ad_created", 3, None, None, "Oil"),
            ("admin_login", 2, None, 2, None),
        ]
        assert [line.id for line in lines] == [int(row[0]) for row in before]
        assert {line.occurred_at.isoformat()[:19] for line in lines} == {"2026-01-01T00:00:00"}
        rina = lines[0].subject_public_id
        session.add(AuditEvent(action="logout", actor_user_id=1, subject_type="user", subject_public_id=rina))
        session.add(
            AuditEvent(action="admin_reactivated", actor_user_id=2, subject_type="user", subject_public_id=rina)
        )
        session.commit()  # their numbers are free
    with engine.begin() as conn:
        _line(conn, 1, None, "login", "written by the old server")  # takes the number of the logout

    command.downgrade(config, BEFORE)

    after = _old(engine)
    assert after[: len(before)] == before
    assert sorted(row[1:5] for row in after[len(before) :]) == [
        ("1", "2", "admin_reactivated", "None"),
        ("1", "None", "login", "written by the old server"),
        ("1", "None", "logout", "None"),
    ]
    assert not {"audit_events", "ad_events"} & set(inspect(engine).get_table_names())
    with engine.begin() as conn:
        _line(conn, 1, None, "login", None)  # the old code can go on
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)
    with make_sessionmaker(engine)() as session:
        assert len(session.scalars(select(AuditEvent)).all()) == len(after) + 1
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_copy_works_in_batches_and_can_run_again(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _people(conn)
        for _ in range(1001):  # one more than a batch
            _line(conn, 1, None, "login", None)

    command.upgrade(config, "0050")
    command.stamp(config, "0049")
    command.upgrade(config, "head")

    with engine.connect() as conn:
        assert conn.scalar(text("select count(*) from audit_events")) == 1001
    command.downgrade(config, BEFORE)
    assert len(_old(engine)) == 1001
    engine.dispose()
