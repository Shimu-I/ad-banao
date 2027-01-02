"""A product without its background: kept next to the photo, used by ads, checked, backed up (P5-16).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-CUT-001 to 006, IT-DB-022).
"""

import hashlib
import io
import json
import zipfile

import pytest
from PIL import Image
from sqlalchemy import inspect, select

from alembic import command
from app.core.security_policy import app_csp
from app.db.models import AdVersion, File, ProductImage
from app.db.session import make_engine
from tests.integration.test_account_data import app, person, restore, rows, with_content, zip_of  # noqa: F401
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)
from tests.unit.test_cutout_picture import RED, WALL, outline, photo

MORE = outline(box=(0.2, 0.2, 0.8, 0.8))


class Shop:
    """A seller with one product whose photo has a wall behind it."""

    def __init__(self, app, email="rina@example.com"):  # noqa: F811
        self.client = person(app, email)
        with_content(self.client)
        self.product = self.client.get("/api/v1/products").json()["items"][0]["id"]
        self.at = f"/api/v1/products/{self.product}"
        self.take(photo())

    def take(self, data):
        answer = self.client.post(f"{self.at}/image", files={"file": ("p.png", data, "image/png")})
        assert answer.status_code == 200, answer.text
        self.sha = answer.json()["product"]["image_sha256"]

    def cut(self, data=None, sha=None):
        return self.client.post(
            f"{self.at}/cutout",
            files={"file": ("cut.png", data or outline(), "image/png")},
            data={"photo_sha256": sha or self.sha},
        )

    def read(self):
        return self.client.get(self.at).json()

    def ad(self, **choices):
        answer = self.client.post(f"{self.at}/ads", json=choices)
        assert answer.status_code == 201, answer.text
        return answer.json()

    def checks(self, ad):
        report = self.client.post(f"/api/v1/ads/{ad['id']}/verify").json()
        return next(one for one in report["checks"] if one["module"] == "integrity")

    def picture(self, ad):
        return Image.open(io.BytesIO(self.client.get(f"/api/v1/ads/{ad['id']}/image").content)).convert("RGB")


@pytest.fixture
def shop(app):  # noqa: F811
    return Shop(app)


def _wall(picture):
    return sum(n for n, c in picture.getcolors(1 << 24) if max(abs(a - b) for a, b in zip(c, WALL, strict=True)) < 6)


def test_a_cutout_is_kept_next_to_the_photo_which_never_changes(shop, rows):  # noqa: F811
    assert shop.read()["has_cutout"] is False
    assert shop.client.get(f"{shop.at}/cutout").status_code == 404

    answer = shop.cut()

    assert answer.status_code == 200, answer.text
    assert answer.json()["has_cutout"] is True
    assert answer.json()["image_sha256"] == shop.sha
    assert shop.client.get(f"{shop.at}/photo").content == photo()
    image = rows.scalars(select(ProductImage)).one()
    assert (image.file.kind, image.file.sha256) == ("product_photo", shop.sha)
    assert (image.cutout.kind, image.cutout.mime_type) == ("cutout", "image/png")
    stored = shop.client.get(f"{shop.at}/cutout").content
    assert hashlib.sha256(stored).hexdigest() == image.cutout.sha256
    cut = Image.open(io.BytesIO(stored))
    assert (cut.getpixel((400, 300)), cut.getpixel((5, 5))) == ((*RED, 255), (0, 0, 0, 0))  # not the browser's blue


def test_what_cannot_be_used_is_refused(shop, app):  # noqa: F811
    assert shop.cut(sha="0" * 64).status_code == 409  # made from another photo
    assert shop.cut(sha="nonsense").status_code == 422
    assert shop.cut(outline((300, 300))).json()["error"]["code"] == "wrong_shape"
    assert shop.cut(b"no picture").status_code == 422
    stranger = person(app, "karim@example.com")
    assert stranger.get(f"{shop.at}/cutout").status_code == 404
    refused = stranger.post(
        f"{shop.at}/cutout", files={"file": ("c.png", outline(), "image/png")}, data={"photo_sha256": shop.sha}
    )
    assert refused.status_code == 404
    shop.client.post(f"{shop.at}/archive")
    assert shop.cut().status_code == 409
    assert shop.read()["has_cutout"] is False


def test_a_new_photo_or_cutout_takes_the_place_of_the_old_one(shop, rows):  # noqa: F811
    def cutouts():
        rows.expire_all()
        return [file.deleted_at is None for file in rows.scalars(select(File).where(File.kind == "cutout"))]

    shop.cut()
    shop.take(photo())  # the same photo again
    assert shop.read()["has_cutout"] is True
    shop.cut(MORE)
    assert sorted(cutouts()) == [False, True]

    shop.take(photo((640, 480)))

    assert shop.read()["has_cutout"] is False
    assert cutouts() == [False, False]


def test_an_ad_shows_the_cutout_when_asked_and_can_go_back(shop, rows):  # noqa: F811
    assert shop.client.post(f"{shop.at}/ads", json={"cutout": True}).status_code == 422  # there is none yet
    shop.cut()
    plain = shop.ad()
    assert (plain["cutout"], _wall(shop.picture(plain)) > 1000) == (False, True)

    ad = shop.ad(cutout=True)
    at = f"/api/v1/ads/{ad['id']}"
    assert (ad["cutout"], _wall(shop.picture(ad)) < 50) == (True, True)
    check = shop.checks(ad)
    assert check["result"] == "verified"
    assert "without its background" in check["message"]
    assert shop.client.post(f"{at}/approve").json()["approved"] is True

    preview = shop.client.post("/api/v1/render/preview", json={"ad_id": ad["id"], "cutout": False})
    assert _wall(Image.open(io.BytesIO(preview.content)).convert("RGB")) > 200
    back = shop.client.patch(at, json={"cutout": False}).json()
    assert (back["cutout"], back["approved"], _wall(shop.picture(ad)) > 1000) == (False, False, True)
    assert shop.checks(ad)["message"] == "The ad uses your original photo, unchanged."
    assert shop.client.patch(at, json={"headline": "Oil"}).json()["cutout"] is False
    assert shop.client.patch(at, json={"cutout": True}).json()["cutout"] is True
    assert shop.client.patch(at, json={"cutout": None}).status_code == 422
    scenes = rows.scalars(select(AdVersion.scene).where(AdVersion.ad_id == ad["id"])).all()
    assert len({scene["photo_key"] for scene in scenes}) == 1


def test_an_ad_whose_photo_or_cutout_was_changed_is_told(shop):
    shop.cut()
    ad = shop.ad(cutout=True)
    plain = shop.ad()
    shop.cut(MORE)
    assert shop.checks(ad)["result"] == "issue_found"
    assert shop.checks(plain)["result"] == "verified"
    shop.take(photo((640, 480)))
    shop.cut()
    # The cutout belongs to the new photo, this ad to the old one.
    assert shop.client.patch(f"/api/v1/ads/{plain['id']}", json={"cutout": True}).status_code == 409


def test_suggestions_use_the_cutout_the_seller_kept(shop):
    shop.cut()
    wanted = {"product_id": shop.product, "goal": "offer", "segment": "family_shoppers", "language": "en"}
    brief = shop.client.post("/api/v1/briefs", json=wanted).json()["id"]
    design = shop.client.post(f"/api/v1/briefs/{brief}/variants").json()
    ad = shop.client.post(f"/api/v1/designs/{design['id']}/variants/1/pick").json()
    assert ad["cutout"] is True
    assert shop.checks(ad)["result"] == "verified"


def test_a_backup_brings_the_cutout_back_and_leaves_out_a_forged_one(shop, app):  # noqa: F811
    shop.cut()
    shop.ad(cutout=True)
    backup = shop.client.get("/api/v1/users/me/export").content
    karim = person(app, "karim@example.com")
    restore(karim, backup)
    back = karim.get("/api/v1/products").json()["items"][0]
    ad = next(one for one in karim.get("/api/v1/ads").json()["items"] if one["cutout"])
    assert back["has_cutout"] is True
    assert karim.post(f"/api/v1/ads/{ad['id']}/verify").json()["result"] == "verified"

    with zipfile.ZipFile(io.BytesIO(backup)) as saved:
        files = {name: saved.read(name) for name in saved.namelist()}
    old = next(name for name in files if name.startswith("files/cutouts/"))
    forged = outline((800, 600))  # another product, in blue
    new = f"files/cutouts/{hashlib.sha256(forged).hexdigest()}.png"
    document = files.pop("adbanao-backup.json").decode().replace(old[6:], new[6:])
    del files[old]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for name, data in {**files, new: forged, "adbanao-backup.json": document.encode()}.items():
            zf.writestr(name, data)
    assert json.loads(document)
    lima = person(app, "lima@example.com")
    restore(lima, out.getvalue())
    assert lima.get("/api/v1/products").json()["items"][0]["has_cutout"] is False
    assert not any(one["cutout"] for one in lima.get("/api/v1/ads").json()["items"])


def test_the_photo_can_be_read_through_the_app_for_the_page_that_cuts_it(shop, app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app.state.resources.storage, "link", lambda key: "https://bucket.example/x", raising=False)
    assert shop.client.get(f"{shop.at}/photo", follow_redirects=False).status_code == 307
    direct = shop.client.get(f"{shop.at}/photo?direct=true", follow_redirects=False)
    assert (direct.status_code, direct.content) == (200, photo())


def test_the_page_may_run_webassembly_only_when_the_build_has_some(tmp_path):
    index = tmp_path / "index.html"
    index.write_text("<p>hi</p>")
    assert "wasm" not in app_csp(index)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "ort-1a2b.wasm").write_bytes(b"")
    policy = app_csp(index)
    assert "script-src 'self' 'wasm-unsafe-eval';" in policy
    assert "'unsafe-eval'" not in policy


def test_the_migration_goes_up_down_and_up(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for go, revision, there in (
        (command.upgrade, "0061", True),
        (command.downgrade, "0060", False),
        (command.upgrade, "0061", True),
    ):
        go(config, revision)
        columns = {column["name"] for column in inspect(engine).get_columns("product_images")}
        assert ("cutout_file_id" in columns) is there
    engine.dispose()
