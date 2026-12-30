"""Audiences and briefs in the database, through their migration, in a backup and in the audit log (P5-07).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-DB-015 to 018).
"""

import io
import json
import zipfile

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db.models import Audience, AuditEvent, Brief
from app.db.session import make_engine
from tests.integration.test_account_data import app, person, restore, rows, with_content, zip_of  # noqa: F401
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

AUDIENCE = {"name": "Mothers", "age_min": 25, "age_max": 40, "gender_focus": "women", "interests": ["baby"]}
BRIEF = {"goal": "offer", "occasion": "eid", "offer_text": "Buy 2 get 1 free", "language": "bn", "size": "ig"}


def _filled(client):
    """An account with content, an audience and two briefs, one for a segment and one for the audience."""
    with_content(client)
    product = client.get("/api/v1/products").json()["items"][0]["id"]
    audience = client.post("/api/v1/audiences", json=AUDIENCE).json()["id"]
    for buyers in ({"segment": "family_shoppers"}, {"audience_id": audience}):
        made = client.post("/api/v1/briefs", json={"product_id": product, **BRIEF, **buyers})
        assert made.status_code == 201, made.text


def _content(client):
    """Audiences and briefs without what differs between two accounts."""
    own = {"id", "product_id", "audience_id", "created_at", "updated_at"}
    return [
        [{k: v for k, v in row.items() if k not in own} for row in client.get(f"/api/v1/{kind}").json()["items"]]
        for kind in ("audiences", "briefs")
    ]


def _document(backup):
    return json.loads(zipfile.ZipFile(io.BytesIO(backup)).read("adbanao-backup.json"))


@pytest.mark.parametrize(
    "change",
    [
        "update audiences set age_min = 41",
        "update audiences set age_min = 12",
        "update audiences set age_max = 101",
        "update audiences set gender_focus = 'both'",
        "update briefs set segment = null where audience_id is null",
        "update briefs set segment = 'family_shoppers'",
        "update briefs set size = 'poster'",
        "delete from audiences",
        "delete from products",
    ],
)
def test_the_database_refuses_what_makes_no_sense(app, rows, change):  # noqa: F811
    _filled(person(app, "rina@example.com"))

    with pytest.raises(IntegrityError):
        rows.execute(text(change))


def test_the_migration_goes_down_and_up_and_keeps_the_audit_log(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, "0055")
    line = "insert into audit_events (action, subject_type, subject_public_id) values (:action, :kind, :id)"
    with engine.begin() as conn:
        for kind in ("brand", "brief", "audience"):
            conn.execute(text(line), {"action": f"{kind}_created", "kind": kind, "id": "1" * 32})

    command.downgrade(config, "0054")
    with engine.connect() as conn:
        kinds = conn.execute(text("select action, subject_type from audit_events order by id")).all()
    assert kinds == [("brand_created", "brand"), ("brief_created", None), ("audience_created", None)]
    assert {"audiences", "briefs"}.isdisjoint(inspect(engine).get_table_names())
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text(line), {"action": "x", "kind": "brief", "id": "1" * 32})

    command.upgrade(config, "0055")
    for wrong in ({"kind": "cat", "id": "1" * 32}, {"kind": "brief", "id": None}):
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(text(line), {"action": "x", **wrong})  # both rules of the table are still there
    engine.dispose()


def test_a_backup_brings_audiences_and_briefs_back(app):  # noqa: F811
    client, other = person(app, "rina@example.com"), person(app, "karim@example.com")
    _filled(client)

    backup = client.get("/api/v1/users/me/export").content
    assert restore(other, backup).status_code == 200
    assert _content(other) == _content(client)
    [audience] = other.get("/api/v1/audiences").json()["items"]
    assert [brief["audience_id"] for brief in other.get("/api/v1/briefs").json()["items"]] == [None, audience["id"]]

    assert restore(other, backup).status_code == 200  # a second time: the name in use gets a number
    names = [one["name"] for one in other.get("/api/v1/audiences").json()["items"]]
    assert names == ["Mothers", "Mothers (2)"]


def test_an_offer_that_is_over_comes_back_too(app):  # noqa: F811
    client, other = person(app, "rina@example.com"), person(app, "karim@example.com")
    _filled(client)
    document = _document(client.get("/api/v1/users/me/export").content)
    document["briefs"][0]["offer_ends_on"] = "2025-01-31"

    assert restore(other, zip_of(document)).status_code == 200

    assert other.get("/api/v1/briefs").json()["items"][0]["offer_ends_on"] == "2025-01-31"


def test_damaged_entries_of_a_backup_are_left_out(app):  # noqa: F811
    client, other = person(app, "rina@example.com"), person(app, "karim@example.com")
    _filled(client)
    document = _document(client.get("/api/v1/users/me/export").content)
    good_audience, (for_segment, for_audience) = document["audiences"][0], document["briefs"]
    document["audiences"] = [{**good_audience, "age_min": 90}, "no audience"]
    document["briefs"] = [
        for_audience,  # its audience did not come back
        {**for_segment, "goal": "get rich"},
        {**for_segment, "product_id": 999},
        for_segment,
    ]

    assert restore(other, zip_of(document)).status_code == 200

    audiences, briefs = _content(other)
    assert audiences == []
    assert [brief["segment"] for brief in briefs] == ["young_professionals", "family_shoppers"]


def test_deleting_the_account_takes_them_along_and_the_log_names_them(app, rows):  # noqa: F811
    client = person(app, "rina@example.com")
    _filled(client)
    audience, brief = rows.scalars(select(Audience)).one(), rows.scalars(select(Brief).limit(1)).one()
    for action, kind, thing in (("audience_created", "audience", audience), ("brief_created", "brief", brief)):
        line = rows.scalars(select(AuditEvent).where(AuditEvent.action == action).order_by(AuditEvent.id)).first()
        assert (line.subject_type, line.subject_public_id, line.workspace_id) == (
            kind,
            thing.public_id,
            thing.workspace_id,
        )
    rows.rollback()

    assert client.post("/api/v1/users/me/delete", json={"password": "blue-River-42"}).status_code == 204

    assert [rows.scalar(select(func.count()).select_from(model)) for model in (Audience, Brief)] == [0, 0]
