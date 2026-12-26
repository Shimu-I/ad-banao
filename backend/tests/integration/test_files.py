"""The catalogue of stored pictures (P3-05): what an upload, a drawing, a restore and a deletion leave in `files`."""

import io
import threading

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.db.models import Ad, Brand, File, Product, ProductImage, User
from app.db.session import Base, make_engine, make_sessionmaker
from app.domain.catalog import FileKind
from app.domain.images import inspect_image
from app.repositories import FileRepository
from app.services.files import FOLDERS, StorageService, register
from app.services.uow import UnitOfWork
from app.storage.local import LocalStorage
from tests.integration.test_migrations import db_url  # noqa: F401  (a fixture)
from tests.support import factories
from tests.support.plugin import make_app, shared_engine

PASSWORD = "blue-River-42"


def png(color=(200, 60, 40), size=(800, 600)):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def app(tmp_path):
    """The app with an upload folder of its own: other tests check that their picture is new to the storage."""
    Base.metadata.drop_all(bind=shared_engine())
    the_app = make_app()
    the_app.state.resources.storage.root = tmp_path
    with TestClient(the_app):
        yield the_app
    Base.metadata.drop_all(bind=shared_engine())


@pytest.fixture
def rows(app):
    """A session for looking at what was written."""
    with app.state.resources.sessionmaker() as session:
        yield session


class Seller:
    """A signed-up person with one brand."""

    def __init__(self, app, name):
        self.client = TestClient(app)
        body = {"email": f"{name}@example.com", "password": PASSWORD, "display_name": name}
        self.id = self._ok(self.client.post("/api/v1/auth/signup", json=body))["id"]
        self.brand = self._ok(self.client.post("/api/v1/brands", json={"name": "Shonar"}))["id"]

    def _ok(self, response):
        assert response.status_code in (200, 201), response.text
        return response.json()

    def product(self, name, data=None):
        facts = {"brand_id": self.brand, "name": name, "price": "285"}
        product = self._ok(self.client.post("/api/v1/products", json=facts))["id"]
        if data:
            self.upload(f"products/{product}/image", data)
        return product

    def upload(self, path, data):
        return self._ok(self.client.post(f"/api/v1/{path}", files={"file": ("p.png", data, "image/png")}))

    def ad(self, product):
        return self._ok(self.client.post(f"/api/v1/products/{product}/ads", json={}))["id"]


def _files(rows, kind=None):
    rows.expire_all()
    found = rows.scalars(select(File).order_by(File.id)).all()
    return [file for file in found if kind is None or file.kind == kind]


@pytest.mark.tc("API-PROD-004")
def test_an_upload_is_described_and_linked(app, rows):
    rina = Seller(app, "rina")
    data = png()
    product_id = rina.product("Oil", data)

    (file,) = _files(rows)
    brand = rows.get_one(Brand, rina.brand)
    facts = inspect_image(data)
    assert (file.kind, file.mime_type, file.width, file.height) == ("product_photo", "image/png", 800, 600)
    assert (file.sha256, file.byte_size) == (facts.sha256, len(data))
    assert (file.workspace_id, file.created_by, file.deleted_at) == (brand.workspace_id, rina.id, None)
    (image,) = rows.scalars(select(ProductImage)).all()
    assert (image.product_id, image.file_id, image.position, image.is_primary) == (product_id, file.id, 0, True)
    assert app.state.resources.storage.get(file.storage_key) == data


@pytest.mark.tc("API-PROD-004")
def test_the_same_photo_is_one_file_in_a_workspace_and_another_in_the_next(app, rows):
    rina, karim = Seller(app, "rina"), Seller(app, "karim")
    data = png()
    for product in ("Oil", "Jam"):
        rina.product(product, data)
    karim.product("Oil", data)

    files = _files(rows)
    assert len(files) == 2
    assert len({file.storage_key for file in files}) == 1  # the bytes are stored once
    assert {file.created_by for file in files} == {rina.id, karim.id}


@pytest.mark.tc("API-PROD-004")
def test_a_new_photo_takes_the_place_of_the_old_one_which_stays_listed(app, rows):
    rina = Seller(app, "rina")
    first, second = png(), png((1, 2, 3))
    product = rina.product("Oil", first)
    before = rina.client.get(f"/api/v1/products/{product}").json()

    after = rina.upload(f"products/{product}/image", second)["product"]
    again = rina.upload(f"products/{product}/image", second)["product"]

    assert after["image_sha256"] == inspect_image(second).sha256 != before["image_sha256"]
    assert before["updated_at"] < after["updated_at"] == again["updated_at"]
    assert rina.client.get(f"/api/v1/products/{product}/photo").content == second
    assert len(rows.scalars(select(ProductImage)).all()) == 1
    assert [file.sha256 for file in _files(rows)] == [before["image_sha256"], after["image_sha256"]]
    rina.upload(f"products/{product}/image", first)  # back to the first one, which has its row already
    assert len(_files(rows)) == 2


@pytest.mark.tc("API-BRAND-004", "API-AUTH-011")
def test_logos_belong_to_the_workspace_and_profile_photos_to_the_person(app, rows):
    rina, karim = Seller(app, "rina"), Seller(app, "karim")
    data = png(size=(300, 300))
    rina.upload(f"brands/{rina.brand}/logo", data)
    for person in (rina, karim, rina):
        assert person.upload("users/me/avatar", data)["has_avatar"] is True

    (logo,) = _files(rows, "logo")
    avatars = _files(rows, "avatar")
    assert (logo.workspace_id, logo.id) == rows.execute(
        select(Brand.workspace_id, Brand.logo_file_id).where(Brand.id == rina.brand)
    ).one()
    assert [(file.workspace_id, file.created_by) for file in avatars] == [(None, rina.id), (None, karim.id)]
    assert rows.get_one(User, rina.id).avatar_file_id == avatars[0].id
    assert rina.client.delete("/api/v1/users/me/avatar").json()["has_avatar"] is False
    assert len(_files(rows, "avatar")) == 2


@pytest.mark.tc("API-AD-001", "API-AD-004")
def test_every_drawing_of_an_ad_and_its_painted_background_are_listed(app, rows, monkeypatch):
    rina = Seller(app, "rina")
    ad = rina.ad(rina.product("Oil", png()))
    assert rina.client.patch(f"/api/v1/ads/{ad}", json={"size": "story"}).status_code == 200
    monkeypatch.setattr("app.services.ads.backgrounds.available", lambda settings: True)
    monkeypatch.setattr("app.services.ads.backgrounds.generate", lambda settings, prompt: png((9, 9, 9), (1024, 1024)))
    painted = rina.client.post(f"/api/v1/ads/{ad}/ai-background", json={"mood": "festive"})
    assert painted.status_code == 200, painted.text

    drawings, (background,) = _files(rows, "ad_render"), _files(rows, "background")
    assert [(file.width, file.height) for file in drawings] == [(1200, 630), (1080, 1920), (1080, 1920)]
    stored = rows.get_one(Ad, ad)
    assert stored.rendered_image_path == drawings[-1].storage_key
    assert stored.scene["background"] == f"ai:{background.storage_key}"
    storage = app.state.resources.storage
    for file in (*drawings, background):
        data = storage.get(file.storage_key)
        assert (file.sha256, file.byte_size) == (inspect_image(data).sha256, len(data))
        assert file.workspace_id == stored.workspace_id


@pytest.mark.tc("REG-032")
def test_restored_pictures_are_listed_in_the_new_workspace(app, rows):
    rina, karim = Seller(app, "rina"), Seller(app, "karim")
    rina.upload(f"brands/{rina.brand}/logo", png((5, 5, 5), (300, 300)))
    rina.ad(rina.product("Oil", png()))
    backup = rina.client.get("/api/v1/users/me/export").content

    done = karim.client.post("/api/v1/users/me/import", files={"file": ("b.zip", backup, "application/zip")})

    assert done.status_code == 200, done.text
    files = _files(rows)
    described = {
        person.id: {(f.storage_key, f.kind, f.sha256, f.byte_size, f.width) for f in files if f.created_by == person.id}
        for person in (rina, karim)
    }
    assert len(described[rina.id]) == 3
    assert described[karim.id] == described[rina.id]


@pytest.mark.tc("REG-034")
def test_deleting_an_account_deletes_its_files_and_old_drawings_too(app, rows):
    rina, karim = Seller(app, "rina"), Seller(app, "karim")
    shared = png()
    ad = rina.ad(rina.product("Oil", shared))
    assert rina.client.patch(f"/api/v1/ads/{ad}", json={"tagline": "Pure"}).status_code == 200
    rina.upload("users/me/avatar", png((7, 7, 7), (300, 300)))
    karim.product("Oil", shared)
    keys = {file.storage_key for file in _files(rows) if file.created_by == rina.id}
    (kept,) = {file.storage_key for file in _files(rows) if file.created_by == karim.id}

    assert rina.client.post("/api/v1/users/me/delete", json={"password": PASSWORD}).status_code == 204

    assert [file.created_by for file in _files(rows)] == [karim.id]
    assert len(keys) == 4  # the photo, two drawings and the avatar
    storage = app.state.resources.storage
    assert {key for key in keys if storage.exists(key)} == {kept}


def _register_and_fail(uow, brand, image):
    register(uow, brand.workspace_id, factories.owner_of(brand).id, image)
    raise RuntimeError("the disk is full")


@pytest.mark.tc("IT-UOW-001")
def test_the_bytes_come_first_and_a_change_that_fails_leaves_no_row(db_session, model_factories, tmp_path):
    brand = model_factories.BrandFactory.create_sync()
    data, storage = png(), LocalStorage(tmp_path)

    image = StorageService(storage).save(data, inspect_image(data), FileKind.LOGO)
    assert storage.get(image.storage_key) == data
    with (
        pytest.raises(RuntimeError, match="full"),
        UnitOfWork(lambda: db_session, owns_session=False) as uow,
    ):
        _register_and_fail(uow, brand, image)

    assert db_session.scalars(select(File)).all() == []
    assert storage.exists(image.storage_key)  # left for the clean-up (P3-06)


@pytest.mark.tc("IT-UOW-001")
def test_a_file_marked_as_deleted_is_in_use_again_when_it_is_uploaded(db_session, model_factories):
    product = model_factories.ProductFactory.create_sync(image_sha256="a" * 64)
    file = product.photo
    file.deleted_at = file.created_at
    db_session.commit()

    values = {"kind": "product_photo", "storage_key": file.storage_key, "mime_type": "image/jpeg"}
    again = FileRepository(db_session).put(file.workspace_id, model_factories.owner_of(product.brand).id, values)
    db_session.commit()

    assert (again.id, again.deleted_at) == (file.id, None)


@pytest.mark.tc("IT-DB-006")
def test_the_database_protects_files_in_use_and_the_borders_of_workspaces(db_session, model_factories):
    product = model_factories.ProductFactory.create_sync(image_sha256="a" * 64)
    other = model_factories.ProductFactory.create_sync(image_sha256="b" * 64)
    owner = model_factories.owner_of(product.brand)
    owner.avatar_file = File(kind="avatar", storage_key="avatars/a.png", mime_type="image/png", created_by=owner.id)
    db_session.commit()
    theirs, own = other.photo, product.photo.id
    refused = [
        lambda: db_session.execute(delete(File).where(File.id == own)),
        lambda: db_session.execute(delete(File).where(File.id == owner.avatar_file_id)),
        lambda: setattr(product.images[0], "file_id", theirs.id),
        lambda: setattr(product.brand, "logo_file_id", theirs.id),
        lambda: product.images.append(ProductImage(workspace_id=product.workspace_id, position=1, file=product.photo)),
        lambda: product.images.append(
            ProductImage(workspace_id=product.workspace_id, position=1, is_primary=True, file=_another(product))
        ),
        lambda: db_session.add(File(kind="video", storage_key="products/v.mp4", mime_type="video/mp4")),
    ]

    for attempt in refused:
        with pytest.raises(IntegrityError), db_session.begin_nested():
            _write(db_session, attempt)
        db_session.expire_all()

    product.images.append(ProductImage(workspace_id=product.workspace_id, position=1, file=_another(product)))
    db_session.commit()
    assert product.image_sha256 == "a" * 64  # a second picture is not the one ads show


def _write(session, change):
    change()
    session.flush()


def _another(product):
    return File(
        workspace_id=product.workspace_id, kind="product_photo", storage_key="products/x.jpg", mime_type="image/jpeg"
    )


@pytest.mark.tc("LINT-DB-013")
def test_every_folder_the_app_writes_to_has_a_kind():
    assert set(FOLDERS) | {FileKind.BACKGROUND_LIBRARY, FileKind.CUTOUT} == set(FileKind)


@pytest.mark.tc("API-PROD-004")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
def test_two_uploads_of_one_picture_at_the_same_moment_share_a_file(db_url):  # noqa: F811
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    sessions = make_sessionmaker(engine)
    with sessions() as session:
        factories.bind(session)
        try:
            brand = factories.BrandFactory.create_sync()
            home, person = brand.workspace_id, factories.owner_of(brand).id
        finally:
            factories.bind(None)
    values = {"kind": "logo", "storage_key": f"brands/{'a' * 64}.png", "mime_type": "image/png"}
    found = []

    def second_upload():
        with sessions() as session:
            found.append(FileRepository(session).put(home, person, values).id)
            session.commit()

    with sessions() as session:
        first = FileRepository(session).put(home, person, values).id
        thread = threading.Thread(target=second_upload)
        thread.start()
        thread.join(timeout=1)  # it waits for the first one's commit
        assert thread.is_alive()
        session.commit()
    thread.join(timeout=30)

    assert found == [first]
    with sessions() as session:
        assert len(session.scalars(select(File)).all()) == 1
        assert session.scalars(select(Product)).all() == []
    engine.dispose()


# --- pictures that nothing uses any more ----------------------------------------------------------------------------


def _marks(rows, kind):
    """Which pictures of this kind are marked as deleted, in the order they were stored."""
    return [file.deleted_at is not None for file in _files(rows, kind)]


@pytest.mark.tc("IT-STOR-002")
def test_a_replaced_photo_is_marked_and_comes_back_when_it_is_used_again(app, rows):
    rina = Seller(app, "rina")
    first, second = png(), png((1, 2, 3))
    product = rina.product("Oil", first)
    rina.upload(f"products/{product}/image", first)  # the same one again is no replacement
    assert _marks(rows, "product_photo") == [False]

    rina.upload(f"products/{product}/image", second)
    assert _marks(rows, "product_photo") == [True, False]
    rina.upload(f"products/{product}/image", first)
    assert _marks(rows, "product_photo") == [False, True]


@pytest.mark.tc("IT-STOR-002")
def test_a_replaced_photo_that_an_ad_or_another_product_shows_is_not_marked(app, rows):
    rina, karim = Seller(app, "rina"), Seller(app, "karim")
    in_an_ad, shared, new = png(), png((1, 2, 3)), png((4, 5, 6))
    oil, jam, _ = rina.product("Oil", in_an_ad), rina.product("Jam", shared), rina.product("Tea", shared)
    other = karim.product("Oil", in_an_ad)
    ad = rina.ad(oil)

    rina.upload(f"products/{oil}/image", new)
    rina.upload(f"products/{jam}/image", new)
    assert rina.client.patch(f"/api/v1/ads/{ad}", json={"size": "story"}).status_code == 200
    karim.upload(f"products/{other}/image", new)  # no ad of this shop shows the old one

    marked = {(file.created_by, file.sha256) for file in _files(rows, "product_photo") if file.deleted_at is not None}
    assert marked == {(karim.id, inspect_image(in_an_ad).sha256)}
    assert not any(_marks(rows, "ad_render"))  # the history shows every drawing


@pytest.mark.tc("IT-STOR-002")
def test_replaced_logos_and_profile_photos_are_marked(app, rows):
    rina = Seller(app, "rina")
    first, second = png(size=(300, 300)), png((1, 2, 3), (300, 300))
    for data in (first, second):
        rina.upload(f"brands/{rina.brand}/logo", data)
        rina.upload("users/me/avatar", data)
    assert (_marks(rows, "logo"), _marks(rows, "avatar")) == ([True, False], [True, False])

    assert rina.client.delete("/api/v1/users/me/avatar").status_code == 200

    assert _marks(rows, "avatar") == [True, True]
