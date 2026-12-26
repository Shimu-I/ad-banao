"""The P3-07 revisions (0042-0044): every ad becomes version 1 with its picture, post texts and approval, and back."""

import json

import pytest
from sqlalchemy import func, inspect, select, text

from alembic import command
from app.db.models import (
    Ad,
    AdApproval,
    AdPostText,
    AdVersion,
    Brand,
    Product,
    User,
    WorkspaceMember,
)
from app.db.session import make_engine, make_sessionmaker
from tests.integration.test_migrations import LAST_WITH_OLD_COLUMNS, _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0041"
DAY = "2026-01-01 00:00:00.000000"
RENDER = f"ads/{'e' * 64}.png"
HASH, OTHER_HASH = "1" * 64, "2" * 64
TABLES = {"ad_versions", "ad_renders", "ad_post_texts", "ad_approvals"}
OLD = (
    "select id, headline, status, rendered_image_path, scene, content_hash, approved_content_hash, approved_at, "
    "updated_at from ads order by id",
    "select id, ad_id, content_hash from verification_reports order by id",
)
SCENE = {
    "version": 1, "size": "ig", "headline": "Fresh", "copy_source": "gemini",
    "post": {"texts": {"facebook": "Hello", "whatsapp": "", "elsewhere": "Hi"}, "info": {}},
}  # fmt: skip


def _run(conn, statement, **values):
    conn.execute(text(statement), {"day": DAY} | values)


def _shop(conn):
    _run(
        conn,
        "insert into users (email, display_name, language, created_at, updated_at) "
        "values ('rina@example.com', 'Rina', 'en', :day, :day)",
    )
    _run(
        conn,
        "insert into brands (user_id, name, fonts, created_at, updated_at) values (1, 'Shonar', '[]', :day, :day)",
    )
    _run(
        conn,
        "insert into products (brand_id, name, currency, created_at, updated_at) values (1, 'Oil', 'BDT', :day, :day)",
    )
    _run(
        conn,
        "insert into files (workspace_id, kind, storage_key, mime_type, created_by, created_at) "
        "values (1, 'ad_render', :key, 'image/png', 1, :day)",
        key=RENDER,
    )


def _ad(conn, scene, *, render=RENDER, content=HASH, approved=None):
    _run(
        conn,
        "insert into ads (product_id, headline, language, status, rendered_image_path, scene, content_hash, "
        "approved_content_hash, approved_at, created_at, updated_at) "
        "values (1, 'Fresh', 'en', :status, :render, :scene, :content, :approved, :approved_at, :day, :day)",
        status="approved" if approved and approved == content else "draft",
        render=render,
        scene=None if scene is None else json.dumps(scene),
        content=content,
        approved=approved,
        approved_at=DAY if approved else None,
    )


def _old_rows(engine):
    with engine.connect() as conn:
        return [[tuple(map(str, row)) for row in conn.execute(text(query))] for query in OLD]


@pytest.mark.tc("IT-DB-003", "LINT-DB-012")
def test_every_ad_becomes_version_one_and_goes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _shop(conn)
        _ad(conn, SCENE, approved=HASH)
        _ad(conn, {**SCENE, "copy_source": "gpt", "size": "poster"}, approved=OTHER_HASH)  # edited since its approval
        _ad(conn, None, render=None, content=None)  # from before designs were saved
        for ad_id, content in ((1, OTHER_HASH), (1, HASH), (2, None), (3, None)):
            _run(
                conn,
                "insert into verification_reports (ad_id, content_hash, created_at) values (:ad, :content, :day)",
                ad=ad_id,
                content=content,
            )
    before = _old_rows(engine)

    for revision in ("0042", "0043", "0044"):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        assert _old_rows(engine) == before, revision  # updated_at too: this is not a change of the ad
        command.upgrade(config, revision)
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)

    with make_sessionmaker(engine)() as session:
        ads = session.scalars(select(Ad).order_by(Ad.id)).all()
        versions = [ad.current_version for ad in ads]
        assert [(one.version_no, one.ad_id, one.workspace_id, one.created_by) for one in versions] == [
            (1, ad.id, ad.workspace_id, 1) for ad in ads
        ]
        assert [one.copy_source for one in versions] == ["gemini", "mixed", "basic"]
        assert [one.renderer_version for one in versions] == [None, None, None]
        assert (ads[0].scene, ads[2].scene) == (SCENE, None)
        assert [ad.rendered_image_path for ad in ads] == [RENDER, RENDER, None]
        assert [[render.size for render in one.renders] for one in versions] == [["ig"], ["fb"], []]
        assert [ad.approval_is_valid for ad in ads] == [True, False, False]
        approval = session.scalars(select(AdApproval)).one()
        assert (approval.ad_version_id, approval.approved_by, approval.approved_at.year) == (versions[0].id, 1, 2026)
        posts = session.execute(select(AdPostText.ad_version_id, AdPostText.platform, AdPostText.body)).all()
        assert sorted(posts) == [(versions[0].id, "facebook", "Hello"), (versions[1].id, "facebook", "Hello")]
        reports = session.scalars(text("select ad_version_id from verification_reports order by id")).all()
        assert reports == [None, versions[0].id, None, None]

    command.downgrade(config, BEFORE)
    assert _old_rows(engine) == before
    assert not TABLES & set(inspect(engine).get_table_names())
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_downgrade_gives_the_old_code_the_current_version(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _shop(conn)
        _ad(conn, SCENE, approved=HASH)
    command.upgrade(config, "head")
    with make_sessionmaker(engine)() as session:
        ad = session.scalars(select(Ad)).one()
        scene = {**SCENE, "headline": "Second"}
        ad.current_version = AdVersion(
            ad=ad, workspace_id=ad.workspace_id, version_no=2, scene=scene, content_hash=OTHER_HASH, copy_source="you"
        )
        ad.status = "draft"
        session.commit()

    command.downgrade(config, BEFORE)

    with engine.connect() as conn:
        row = conn.execute(text("select scene, content_hash, approved_content_hash, approved_at from ads")).one()
    stored = row.scene if isinstance(row.scene, dict) else json.loads(row.scene)
    assert (stored["headline"], row.content_hash, row.approved_content_hash, row.approved_at) == (
        "Second",
        OTHER_HASH,
        None,
        None,
    )
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_backfill_of_versions_works_in_batches_and_can_run_again(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _shop(conn)
        for _ in range(1001):  # one more than a batch
            _ad(conn, SCENE)

    command.upgrade(config, "0044")
    command.stamp(config, "0043")
    command.upgrade(config, "head")

    with make_sessionmaker(engine)() as session:
        assert session.scalar(select(func.count(AdVersion.id))) == 1001
        assert session.scalar(select(func.count(Ad.id)).where(Ad.current_version_id.is_(None))) == 0
    engine.dispose()


@pytest.mark.tc("IT-DB-002")
def test_a_database_of_schema_0008_arrives_whole(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, "0008")
    with engine.begin() as conn:
        for number, name in enumerate(("rina", "karim", "mitu"), start=1):
            _run(
                conn,
                "insert into users (email, password_hash, display_name, role, is_active, language, created_at, "
                "updated_at) values (:email, 'x', :name, 'user', true, 'en', :day, :day)",
                email=f"{name}@example.com",
                name=name,
            )
            _run(
                conn,
                "insert into brands (user_id, name, primary_colors, secondary_colors, fonts, is_archived, created_at, "
                "updated_at) values (:user, 'Shonar', '[\"#112233\"]', '[]', '[]', false, :day, :day)",
                user=number,
            )
            _run(
                conn,
                "insert into products (brand_id, name, price, currency, specs, allowed_claims, key_features, "
                "image_path, is_archived, created_at, updated_at) "
                "values (:brand, 'Oil', 285, 'BDT', '{}', '[]', '[\"Pure\"]', :photo, false, :day, :day)",
                brand=number,
                photo=f"products/{number:064x}.jpg",
            )
            _run(
                conn,
                "insert into ads (product_id, headline, language, status, rendered_image_path, scene, content_hash, "
                "created_at, updated_at) values (:product, :name, 'en', 'draft', :render, :scene, :hash, :day, :day)",
                product=number,
                name=name,
                render=f"ads/{number:064x}.png",
                scene=json.dumps({**SCENE, "headline": name}),
                hash=f"{number:064x}",
            )

    command.upgrade(config, "head")

    with make_sessionmaker(engine)() as session:
        for model in (User, Brand, Product, Ad, AdVersion, WorkspaceMember):
            assert session.scalar(select(func.count()).select_from(model)) == 3, model.__name__
        ads = session.scalars(select(Ad).order_by(Ad.id)).all()
        assert [(ad.scene["headline"], ad.current_version.version_no) for ad in ads] == [
            ("rina", 1),
            ("karim", 1),
            ("mitu", 1),
        ]
        assert [ad.rendered_image_path for ad in ads] == [f"ads/{number:064x}.png" for number in (1, 2, 3)]
        assert [ad.product.image_path for ad in ads] == [f"products/{number:064x}.jpg" for number in (1, 2, 3)]
        assert len({ad.workspace_id for ad in ads}) == 3
        owners = session.execute(select(WorkspaceMember.workspace_id, WorkspaceMember.user_id)).all()
        assert set(owners) == {(ad.workspace_id, ad.current_version.created_by) for ad in ads}
    engine.dispose()
