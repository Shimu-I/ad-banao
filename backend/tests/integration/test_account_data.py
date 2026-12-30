"""What a person can do with their own data: back it up, restore it, delete the account, report a problem (P2-15).

These pin the behaviour the routes had before the work moved into services.
"""

import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app.db.models import AuditEvent, Brand, Notification, User, UserSession
from app.db.session import Base
from tests.support.plugin import make_app, shared_engine

PASSWORD = "blue-River-42"
JSON_NAME = "adbanao-backup.json"


@pytest.fixture
def app():
    Base.metadata.drop_all(bind=shared_engine())
    the_app = make_app()
    with TestClient(the_app):  # runs the lifespan, which makes the tables
        yield the_app
    Base.metadata.drop_all(bind=shared_engine())


@pytest.fixture
def rows(app):
    """A session for looking at what was written."""
    with app.state.resources.sessionmaker() as session:
        yield session


def person(app, email):
    client = TestClient(app)
    body = {"email": email, "password": PASSWORD, "display_name": email.split("@")[0]}
    assert client.post("/api/v1/auth/signup", json=body).status_code == 201
    return client


def picture():
    out = io.BytesIO()
    Image.new("RGB", (800, 800), (20, 120, 60)).save(out, "PNG")
    return {"file": ("photo.png", out.getvalue(), "image/png")}


def with_content(client):
    brand = client.post("/api/v1/brands", json={"name": "Shonar", "primary_colors": ["#112233"]}).json()["id"]
    facts = {"brand_id": brand, "name": "Oil", "price": "285.50", "original_price": "320", "unit": "500 ml"}
    product = client.post("/api/v1/products", json=facts).json()["id"]
    assert client.post(f"/api/v1/products/{product}/image", files=picture()).status_code == 200
    made = client.post(f"/api/v1/products/{product}/ads", json={})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def restore(client, data, name="backup.zip"):
    return client.post("/api/v1/users/me/import", files={"file": (name, data, "application/zip")})


def zip_of(document, **files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr(JSON_NAME, document if isinstance(document, str) else json.dumps(document))
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


@pytest.mark.tc("REG-033")
def test_a_backup_holds_the_content_and_every_picture_but_no_password(app):
    client = person(app, "rina@example.com")
    with_content(client)

    response = client.get("/api/v1/users/me/export")

    assert response.headers["content-type"] == "application/zip"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-disposition"].startswith('attachment; filename="adbanao-backup-20')
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    document = json.loads(archive.read(JSON_NAME))
    product, ad = document["products"][0], document["ads"][0]
    assert (product["price"], product["original_price"], product["unit"]) == ("285.50", "320.00", "500 ml")
    pictures = {f"files/{product['image_key']}", f"files/{ad['rendered_image_key']}"}
    assert pictures <= set(archive.namelist())
    assert "password" not in json.dumps(document)


@pytest.mark.tc("REG-032")
def test_another_account_can_restore_a_backup_and_its_ads_come_back_as_drafts(app, rows):
    client = person(app, "rina@example.com")
    ad = with_content(client)
    client.post(f"/api/v1/ads/{ad}/verify")
    assert client.post(f"/api/v1/ads/{ad}/approve").status_code == 200
    backup = client.get("/api/v1/users/me/export").content
    other = person(app, "karim@example.com")

    response = restore(other, backup)

    assert response.json() == {"brands": 1, "products": 1, "ads": 1}
    brand = other.get("/api/v1/brands").json()["items"][0]
    product = other.get("/api/v1/products").json()["items"][0]
    restored = other.get("/api/v1/ads").json()["items"][0]
    assert (brand["name"], brand["primary_colors"]) == ("Shonar", ["#112233"])
    assert (product["name"], product["price"], product["brand_id"]) == ("Oil", "285.50", brand["id"])
    assert restored["status"] == "draft"
    assert other.get(f"/api/v1/ads/{restored['id']}/image").status_code == 200
    line = rows.scalar(select(AuditEvent).where(AuditEvent.action == "backup_restored"))
    assert line.detail == "1 brands, 1 products, 1 ads"


@pytest.mark.tc("REG-032")
@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"not a zip", "That is not a ZIP file."),
        (zip_of({"format": "something else"}), "That ZIP is not an AdBanao backup."),
        (zip_of("{broken"), "That backup is not readable."),
    ],
)
def test_a_file_that_is_no_backup_is_refused_and_changes_nothing(app, rows, data, message):
    client = person(app, "rina@example.com")

    response = restore(client, data)

    assert response.status_code == 400
    assert response.json()["error"]["message"] == message
    assert rows.scalars(select(Brand)).all() == []


@pytest.mark.tc("REG-032")
def test_a_picture_that_does_not_match_its_name_is_left_out(app):
    client = person(app, "rina@example.com")
    key = f"brands/{'0' * 64}.png"
    brand = {"id": 1, "name": "Shonar", "logo_key": key}
    document = {"format": "adbanao-backup", "version": 1, "brands": [brand]}

    response = restore(client, zip_of(document, **{f"files/{key}": picture()["file"][1]}))

    assert response.json() == {"brands": 1, "products": 0, "ads": 0}
    assert client.get("/api/v1/brands").json()["items"][0]["logo_path"] is None


@pytest.mark.tc("REG-034")
def test_deleting_the_account_removes_everything_and_keeps_an_anonymous_line(app, rows):
    client = person(app, "rina@example.com")
    with_content(client)
    other = person(app, "karim@example.com")

    response = client.post("/api/v1/users/me/delete", json={"password": PASSWORD})

    assert response.status_code == 204
    assert client.get("/api/v1/users/me").status_code == 401
    assert [user.email for user in rows.scalars(select(User))] == ["karim@example.com"]
    assert rows.scalars(select(Brand)).all() == []
    assert len(rows.scalars(select(UserSession)).all()) == 1
    line = rows.scalar(select(AuditEvent).where(AuditEvent.action == "account_deleted"))
    assert (line.subject_public_id, line.actor_user_id, line.detail) == (None, None, "an account was deleted")
    assert other.get("/api/v1/users/me").status_code == 200


@pytest.mark.tc("REG-034")
def test_a_wrong_password_deletes_nothing(app):
    client = person(app, "rina@example.com")

    response = client.post("/api/v1/users/me/delete", json={"password": "wrong-Password-1"})

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "That password is not right."
    assert client.get("/api/v1/users/me").status_code == 200


@pytest.mark.tc("REG-034")
def test_the_only_admin_cannot_delete_their_account_until_there_is_another(app, rows):
    client = person(app, "rina@example.com")
    person(app, "karim@example.com")
    rina, karim = rows.scalars(select(User).order_by(User.id))
    rina.role = "admin"
    rows.commit()

    refused = client.post("/api/v1/users/me/delete", json={"password": PASSWORD})
    karim.role = "admin"
    rows.commit()
    accepted = client.post("/api/v1/users/me/delete", json={"password": PASSWORD})

    assert refused.status_code == 409
    assert "only admin" in refused.json()["error"]["message"]
    assert accepted.status_code == 204


@pytest.mark.tc("API-REPORT-003", "API-REPORT-001")
def test_a_problem_report_reaches_the_admins_and_is_limited_per_day(app, rows):
    client = person(app, "rina@example.com")
    person(app, "karim@example.com")
    admin = rows.scalar(select(User).where(User.email == "karim@example.com"))
    admin.role = "admin"
    rows.commit()

    short = client.post("/api/v1/reports", json={"message": "  bad  "})
    sent = [client.post("/api/v1/reports", json={"message": "The page is empty", "page": "ads"}) for _ in range(11)]

    assert short.status_code == 422
    assert [response.status_code for response in sent] == [201] * 10 + [429]
    notes = rows.scalars(select(Notification)).all()
    assert {(note.user_id, note.title, note.body) for note in notes if note.kind == "report"} == {
        (admin.id, "New problem report", "rina: The page is empty")
    }


@pytest.mark.tc("API-NOTIF-002")
def test_marking_notifications_read_touches_only_ones_own(app, rows):
    rina, karim = person(app, "rina@example.com"), person(app, "karim@example.com")
    rina_id, karim_id = rows.scalars(select(User.id).order_by(User.id))
    rows.add_all([Notification(user_id=owner, title="Hello") for owner in (rina_id, rina_id, karim_id)])
    rows.commit()
    first, _, foreign = rows.scalars(select(Notification.id).order_by(Notification.id))

    assert rina.post(f"/api/v1/notifications/{foreign}/read").status_code == 404
    assert rina.post(f"/api/v1/notifications/{first}/read").status_code == 204
    assert rina.get("/api/v1/notifications").json()["unread"] == 1
    assert rina.post("/api/v1/notifications/read-all").status_code == 204
    assert rina.get("/api/v1/notifications").json()["unread"] == 0
    assert karim.get("/api/v1/notifications").json()["unread"] == 1


@pytest.mark.tc("REG-032", "REG-006")
def test_restoring_twice_numbers_the_names_that_are_in_use(app):
    client = person(app, "rina@example.com")
    document = {
        "format": "adbanao-backup",
        "version": 1,
        "brands": [
            {"id": 1, "name": "Shonar"},
            {"id": 2, "name": "SHONAR"},
            {"id": 3, "name": "Old", "is_archived": 1},
        ],
        "products": [{"id": n, "brand_id": 1, "name": "Oil"} for n in (1, 2)],
    }

    for _ in range(2):
        assert restore(client, zip_of(document)).json() == {"brands": 3, "products": 2, "ads": 0}

    brands = client.get("/api/v1/brands?include_archived=true").json()["items"]
    products = client.get("/api/v1/products").json()["items"]
    assert [b["name"] for b in brands] == ["Shonar", "SHONAR (2)", "Old", "Shonar (3)", "SHONAR (4)", "Old"]
    assert [p["name"] for p in products] == ["Oil", "Oil (2)"] * 2


@pytest.mark.tc("REG-032", "IT-DB-005")
def test_a_backup_changed_by_hand_cannot_bring_in_what_the_database_refuses(app):
    client = person(app, "rina@example.com")
    good = {"price": "100", "currency": "USD"}
    wanted = [
        ({"price": "100", "original_price": "100.001"}, ("100.00", None, "BDT")),
        ({**good, "original_price": "90"}, ("100.00", None, "USD")),
        ({**good, "original_price": "120"}, ("100.00", "120.00", "USD")),
        ({"price": "100", "currency": "XYZ"}, (None, None, "BDT")),
        ({"price": "-1"}, (None, None, "BDT")),
        ({"price": "9999999999.999"}, ("9999999999.99", None, "BDT")),
    ]
    document = {
        "format": "adbanao-backup",
        "version": 1,
        "brands": [{"id": 1, "name": "Shonar", "primary_colors": ["red", "#abc", "#AABBCC"]}],
        "products": [
            {"id": n, "brand_id": 1, "name": f"P{n}", "specs": {"k" * 101: "x", "weight": "1 kg"}, **values}
            for n, (values, _) in enumerate(wanted)
        ],
    }

    assert restore(client, zip_of(document)).json() == {"brands": 1, "products": len(wanted), "ads": 0}

    assert client.get("/api/v1/brands").json()["items"][0]["primary_colors"] == ["#AABBCC"]
    products = client.get("/api/v1/products").json()["items"]
    assert [(p["price"], p["original_price"], p["currency"]) for p in products] == [kept for _, kept in wanted]
    assert all(p["specs"] == {"weight": "1 kg"} for p in products)
