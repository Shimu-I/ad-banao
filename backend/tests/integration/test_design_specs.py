"""Stored designs: planning a brief, the table and its migration, the backup and other workspaces (P5-10).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-PLAN-001 to 005).
"""

import io
import json
import zipfile

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.ai.router import AiRouter, AiTask
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.db.models import Ad, AdVersion, Brief, DesignSpecRecord, Product, User
from app.db.session import make_engine
from app.services.planner import PlannerService
from app.services.uow import request_units
from tests.integration.test_account_data import app, person, restore, rows, with_content, zip_of  # noqa: F401
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)


class Silent:
    """A provider that notes whether a transaction is open while it is asked, and then gives up on its reply."""

    name = "silent"

    def __init__(self, session):
        self.session, self.open = session, []

    def complete(self, prompt):
        self.open.append(self.session.in_transaction())
        return "no JSON"


@pytest.fixture
def seller(app, rows):  # noqa: F811
    """A seller with a brief, and the planner on their session: (client, user id, brief id, planner, provider)."""
    client = person(app, "rina@example.com")
    with_content(client)
    product = client.get("/api/v1/products").json()["items"][0]["id"]
    made = client.post("/api/v1/briefs", json={"product_id": product, "goal": "sell_now"})
    assert made.status_code == 201, made.text
    user_id = rows.scalar(select(User.id).where(User.email == "rina@example.com"))
    rows.rollback()
    provider = Silent(rows)
    planner = PlannerService(request_units(rows), AiRouter({AiTask.PLAN: [provider]}, {}))
    return client, user_id, made.json()["id"], planner, provider


def test_a_plan_is_stored_with_what_it_was_made_from(seller, rows):  # noqa: F811
    _, user_id, brief_id, planner, provider = seller

    design = planner.plan(user_id, brief_id)

    row = rows.scalars(select(DesignSpecRecord)).one()
    assert provider.open == [False, False]  # never while the AI is asked
    assert (design.id, design.brief_id, design.source) == (row.id, brief_id, "basic")
    assert (row.playbook_version, row.created_by, len(row.spec["variants"])) == (1, user_id, 3)
    assert design.spec.model_dump(mode="json") == row.spec
    assert row.workspace_id == rows.get_one(Brief, brief_id).workspace_id


def test_a_foreign_an_archived_and_an_unready_brief_are_not_planned(seller, app, rows):  # noqa: F811
    client, user_id, brief_id, planner, provider = seller
    person(app, "karim@example.com")
    stranger = rows.scalar(select(User.id).where(User.email == "karim@example.com"))

    for who, which in ((stranger, brief_id), (user_id, 999)):
        with pytest.raises(NotFoundError):
            planner.plan(who, which)
    rows.rollback()
    client.post(f"/api/v1/briefs/{brief_id}/archive")
    with pytest.raises(ConflictError):
        planner.plan(user_id, brief_id)
    rows.rollback()
    client.post(f"/api/v1/briefs/{brief_id}/restore")
    rows.get_one(Product, rows.get_one(Brief, brief_id).product_id).price = None
    rows.commit()
    with pytest.raises(ValidationFailedError):
        planner.plan(user_id, brief_id)

    assert provider.open == []
    assert rows.scalar(select(func.count(DesignSpecRecord.id))) == 0


def test_the_database_keeps_designs_with_their_brief_and_their_workspace(seller, app, rows):  # noqa: F811
    client, user_id, brief_id, planner, _ = seller
    planner.plan(user_id, brief_id)
    other = person(app, "karim@example.com")
    with_content(other)
    foreign = rows.scalar(select(AdVersion.id).join(Ad, Ad.id == AdVersion.ad_id).order_by(Ad.id.desc()).limit(1))
    own = rows.scalar(select(AdVersion.id).order_by(AdVersion.id).limit(1))
    design = rows.scalar(select(DesignSpecRecord.id))
    link = text("update ad_versions set design_spec_id = :design where id = :version")

    for statement, values in (
        (link, {"design": design, "version": foreign}),
        (link, {"design": 999, "version": own}),
        (text("delete from briefs"), {}),
        (text("update design_specs set source = 'magic'"), {}),
    ):
        with pytest.raises(IntegrityError):
            rows.execute(statement, values)
        rows.rollback()
    rows.execute(link, {"design": design, "version": own})
    rows.commit()

    assert client.post("/api/v1/users/me/delete", json={"password": "blue-River-42"}).status_code == 204
    assert rows.scalar(select(func.count(DesignSpecRecord.id))) == 0


def test_a_backup_brings_designs_back_and_leaves_out_damaged_ones(seller, app, rows):  # noqa: F811
    client, user_id, brief_id, planner, _ = seller
    spec = planner.plan(user_id, brief_id).spec
    backup = client.get("/api/v1/users/me/export").content
    document = json.loads(zipfile.ZipFile(io.BytesIO(backup)).read("adbanao-backup.json"))
    other = person(app, "karim@example.com")

    assert restore(other, backup).status_code == 200
    rows.rollback()
    first, second = rows.scalars(select(DesignSpecRecord).order_by(DesignSpecRecord.id)).all()
    assert (second.spec, second.source, second.playbook_version) == (first.spec, "basic", 1)
    assert second.brief_id != brief_id
    assert second.spec == spec.model_dump(mode="json")
    rows.rollback()

    good = document["design_specs"][0]
    document["design_specs"] = [
        "no design",
        {**good, "brief_id": 999},
        {**good, "source": "magic"},
        {**good, "spec": {**good["spec"], "variants": []}},
        good,
    ]
    assert restore(other, zip_of(document)).status_code == 200
    rows.rollback()
    assert rows.scalar(select(func.count(DesignSpecRecord.id))) == 3


def test_the_migration_goes_up_down_and_up(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for go, revision, there in (
        (command.upgrade, "0057", True),
        (command.downgrade, "0056", False),
        (command.upgrade, "0057", True),
    ):
        go(config, revision)
        found = inspect(engine)
        links = [key["referred_table"] for key in found.get_foreign_keys("ad_versions")]
        assert (found.has_table("design_specs"), "design_specs" in links) == (there, there)
        assert "v_ad_state" in found.get_view_names()
    engine.dispose()
