"""The P3-05 revisions (0038-0040): every picture that rows name is listed in files and linked, and back."""

import json

import pytest
from sqlalchemy import func, inspect, select, text

from alembic import command
from app.db.models import Brand, File, Product, ProductImage, User
from app.db.session import make_engine, make_sessionmaker
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0037"
DAY = "2026-01-01 00:00:00.000000"
STORED_ON = "2025-12-01 00:00:00.000000"
PHOTO, OLD_PHOTO = f"products/{'a' * 64}.jpg", f"products/{'b' * 64}.png"
NEW_PHOTO = f"products/{'9' * 64}.jpg"
LOGO, AVATAR = f"brands/{'c' * 64}.png", f"avatars/{'d' * 64}.webp"
RENDER, PAINTED = f"ads/{'e' * 64}.png", f"backgrounds/{'f' * 64}.jpg"
OLD = (
    "select id, avatar_path, updated_at from users order by id",
    "select id, logo_path, updated_at from brands order by id",
    "select id, image_path, image_sha256, updated_at from products order by id",
    "select id, rendered_image_path, scene, updated_at from ads order by id",
)


def _run(conn, statement, **values):
    conn.execute(text(statement), {"day": DAY} | values)


def _person(conn, name, avatar=None):
    """An account with a workspace of its own, whose id is the account's."""
    _run(
        conn,
        "insert into users (email, display_name, language, avatar_path, created_at, updated_at) "
        "values (:email, :name, 'en', :avatar, :day, :day)",
        email=f"{name}@example.com",
        name=name,
        avatar=avatar,
    )


def _brand(conn, user_id, logo=None):
    _run(
        conn,
        "insert into brands (user_id, name, fonts, logo_path, created_at, updated_at) "
        "values (:user, 'Shonar', '[]', :logo, :day, :day)",
        user=user_id,
        logo=logo,
    )


def _product(conn, brand_id, name, photo=None):
    _run(
        conn,
        "insert into products (brand_id, name, currency, image_path, image_sha256, created_at, updated_at) "
        "values (:brand, :name, 'BDT', :photo, :hash, :day, :day)",
        brand=brand_id,
        name=name,
        photo=photo,
        hash=photo and photo[9:73],
    )


def _ad(conn, product_id, render, scene):
    _run(
        conn,
        "insert into ads (product_id, language, status, rendered_image_path, scene, created_at, updated_at) "
        "values (:product, 'en', 'draft', :render, :scene, :day, :day)",
        product=product_id,
        render=render,
        scene=json.dumps(scene),
    )


def _old_rows(engine):
    with engine.connect() as conn:
        return [[tuple(map(str, row)) for row in conn.execute(text(query))] for query in OLD]


@pytest.mark.tc("IT-DB-003", "LINT-DB-012")
def test_every_picture_a_row_names_is_listed_linked_and_goes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _person(conn, "rina", AVATAR)
        _person(conn, "karim")
        _brand(conn, 1, LOGO)
        _brand(conn, 2)
        _product(conn, 1, "Oil", PHOTO)
        _product(conn, 1, "Same photo", PHOTO)
        _product(conn, 1, "No photo")
        _product(conn, 2, "Oil", PHOTO)
        _ad(conn, 1, RENDER, {"photo_key": OLD_PHOTO, "logo_key": LOGO, "background": f"ai:{PAINTED}"})
        _ad(conn, 1, RENDER, {"photo_key": PHOTO, "logo_key": None, "background": "wood"})
        _ad(conn, 2, None, None)
        _run(
            conn,
            "insert into stored_files (key, content_type, data, size_bytes, created_at) "
            "values (:key, 'image/jpeg', :data, 3, :stored)",
            key=PHOTO,
            data=b"abc",
            stored=STORED_ON,
        )
    before = _old_rows(engine)

    for revision in ("0038", "0039", "0040"):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        assert _old_rows(engine) == before, revision  # updated_at too: this is not a change of the row
        command.upgrade(config, revision)
    command.upgrade(config, "head")

    with make_sessionmaker(engine)() as session:
        rina, karim = session.scalars(select(User).order_by(User.id))
        shonar = session.scalars(select(Brand).order_by(Brand.id)).first()
        photos = [product.image_path for product in session.scalars(select(Product).order_by(Product.id))]
        assert (rina.avatar_path, karim.avatar_path, shonar.logo_path) == (AVATAR, None, LOGO)
        assert photos == [PHOTO, PHOTO, None, PHOTO]
        files = session.scalars(select(File).order_by(File.storage_key, File.id)).all()
        mine, theirs = shonar.workspace_id, session.get_one(Product, 4).workspace_id
        assert [(file.storage_key, file.workspace_id, file.kind, file.created_by) for file in files] == [
            (RENDER, mine, "ad_render", 1),
            (AVATAR, None, "avatar", 1),
            (PAINTED, mine, "background", 1),
            (LOGO, mine, "logo", 1),
            (PHOTO, mine, "product_photo", 1),
            (PHOTO, theirs, "product_photo", 2),
            (OLD_PHOTO, mine, "product_photo", 1),
        ]
        photo = files[4]
        assert (photo.sha256, photo.mime_type, photo.byte_size, photo.width) == ("a" * 64, "image/jpeg", 3, None)
        assert (photo.created_at.year, files[0].created_at.year) == (2025, 2026)
        assert (files[0].mime_type, files[0].byte_size) == ("image/png", None)
        other = File(workspace_id=mine, kind="product_photo", storage_key=NEW_PHOTO, mime_type="image/jpeg")
        session.get_one(Product, 1).photo = other
        rina.avatar_file, shonar.logo_file = None, None
        session.commit()

    command.downgrade(config, BEFORE)
    people, brands, products, ads = _old_rows(engine)
    assert (people[0][1], brands[0][1], products[0][1], products[0][2]) == (
        "None",
        "None",
        NEW_PHOTO,
        "None",
    )
    assert (products[1:], ads) == (before[2][1:], before[3])
    assert not {"files", "product_images"} & set(inspect(engine).get_table_names())
    with engine.connect() as conn:
        assert conn.scalar(text("select count(*) from stored_files")) == 1  # no bytes are lost
    command.upgrade(config, "head")
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_backfill_works_in_batches_and_can_run_again(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _person(conn, "rina")
        _brand(conn, 1)
        for number in range(1001):  # one more than a batch
            _product(conn, 1, f"P{number}", f"products/{number:064x}.jpg")
        _product(conn, 1, "Odd", "somewhere/else.jpg")  # not a name this app makes

    command.upgrade(config, "0040")
    command.stamp(config, "0039")
    command.upgrade(config, "head")

    with make_sessionmaker(engine)() as session:
        assert session.scalar(select(func.count(File.id))) == 1002
        assert session.scalar(select(func.count()).select_from(ProductImage)) == 1002
        assert session.get_one(Product, 1002).image_path == "somewhere/else.jpg"
        assert session.get_one(Product, 1001).image_path == f"products/{1000:064x}.jpg"
    engine.dispose()
