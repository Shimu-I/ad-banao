"""The brand profile in the database, through its migration, and in a backup (P5-06).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-DB-012 to 014).
"""

import io
import json
import zipfile

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db.models import Brand
from app.db.session import make_engine, make_sessionmaker
from tests.integration.test_account_data import app, person, restore, zip_of  # noqa: F401  (app is a fixture)
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

BRANDS = "/api/v1/brands"
PROFILE = {
    "vision": "Pure food",
    "style_text": "Calm",
    "traits": ["premium"],
    "type_pair": "soft",
    "words_always": ["Pure"],
    "words_never": ["cheap", "Cheap"],
    "whatsapp": "+8801711223344",
    "page_name": "Shonar Gram",
    "delivery_area": "Dhaka",
}


def _brand(client):
    [brand] = client.get(BRANDS).json()["items"]
    return {name: brand[name] for name in PROFILE}


@pytest.mark.parametrize("number", ["01711223344", "+880 1711", "+0123456789", "+1234567", "+88017112233x4", ""])
def test_the_database_refuses_a_number_that_is_not_international(db_session, model_factories, number):
    model_factories.BrandFactory.create_sync()

    with pytest.raises(IntegrityError):
        db_session.execute(text("update brands set whatsapp = :number"), {"number": number})


def test_a_changed_list_is_a_change_of_the_brand(db_session, model_factories):
    brand = model_factories.BrandFactory.create_sync()
    db_session.commit()
    for name, value in (("traits", ["bold"]), ("words_always", ["Pure"]), ("words_never", ["cheap"])):
        before = brand.updated_at
        setattr(brand, name, value)
        db_session.commit()
        assert brand.updated_at > before, name
        before = brand.updated_at
        setattr(brand, name, value)  # the same again
        db_session.commit()
        assert brand.updated_at == before, name


def test_the_migration_keeps_brands_and_their_rules_both_ways(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, "0053")
    insert = "insert into brands (workspace_id, name, fonts, public_id) values (1, :name, '[]', :id)"
    with engine.begin() as conn:
        conn.execute(text("insert into workspaces (name, slug, public_id) values ('W', 'w', :id)"), {"id": "0" * 32})
        conn.execute(text(insert), {"name": "Shonar", "id": "1" * 32})

    command.upgrade(config, "head")
    with make_sessionmaker(engine)() as session:
        brand = session.scalars(select(Brand)).one()
        assert (brand.name, brand.vision, brand.traits, brand.palette) == ("Shonar", None, [], [])
        brand.vision, brand.whatsapp = "Pure food", "+8801711223344"
        session.commit()
    command.downgrade(config, "0053")
    assert "vision" not in {column["name"] for column in inspect(engine).get_columns("brands")}
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text(insert), {"name": "SHONAR", "id": "2" * 32})  # the rule for names survived
    command.upgrade(config, "head")
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text(insert), {"name": "SHONAR", "id": "2" * 32})
    engine.dispose()


def test_a_backup_brings_the_profile_back(app):  # noqa: F811
    client, other = person(app, "rina@example.com"), person(app, "karim@example.com")
    profile = {**PROFILE, "words_never": ["cheap"]}
    assert client.post(BRANDS, json={"name": "Shonar", **profile}).status_code == 201

    backup = client.get("/api/v1/users/me/export").content
    document = json.loads(zipfile.ZipFile(io.BytesIO(backup)).read("adbanao-backup.json"))
    answer = restore(other, backup)

    assert {name: document["brands"][0][name] for name in profile} == profile
    assert answer.status_code == 200, answer.text
    assert _brand(other) == profile


def test_a_damaged_or_older_backup_keeps_what_is_right(app):  # noqa: F811
    damaged = {**PROFILE, "traits": ["grumpy"], "type_pair": 5, "whatsapp": "12", "vision": "x" * 301}
    document = {"format": "adbanao-backup", "version": 1, "brands": [{"id": 1, "name": "A", **damaged}]}
    client, other = person(app, "rina@example.com"), person(app, "karim@example.com")

    assert restore(client, zip_of(document)).status_code == 200
    document["brands"] = [{"id": 1, "name": "A"}]
    assert restore(other, zip_of(document)).status_code == 200

    lost = {"traits": [], "type_pair": None, "whatsapp": None, "vision": None, "words_never": ["cheap"]}
    assert _brand(client) == {**PROFILE, **lost}
    assert _brand(other) == {name: [] if isinstance(value, list) else None for name, value in PROFILE.items()}
