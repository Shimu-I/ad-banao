"""Ad versions in the database (P3-07): what it refuses, that versions never change, two edits at the same moment."""

import hashlib
import threading

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.core.errors import ConflictError
from app.db.models import Ad, AdApproval, AdPostText, AdRender, AdVersion
from app.db.session import make_engine, make_sessionmaker
from app.schemas.ads import AdUpdate
from app.services.ads import CHANGED_MEANWHILE, AdService, Drawing
from app.services.files import StoredImage
from app.services.uow import request_units
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)
from tests.support import factories

SCENE = {
    "size": "fb", "template": "forest", "language": "en", "headline": "A", "tagline": "B", "cta": "C",
    "description": "D", "copy_source": "you",
}  # fmt: skip


def _save(session, rows):
    with session.begin_nested():
        session.add_all(rows)
        session.flush()


def _refused(session, *rows):
    with pytest.raises(IntegrityError):
        _save(session, rows)


@pytest.mark.tc("IT-DB-005")
def test_the_database_refuses_what_a_version_cannot_be(db_session, model_factories):
    ad = model_factories.AdFactory.create_sync(scene=SCENE, rendered_image_path=f"ads/{'a' * 64}.png")
    version = ad.current_version
    here = {"workspace_id": ad.workspace_id, "ad_id": ad.id}
    file_id = version.renders[0].file_id

    _refused(db_session, AdVersion(**here, version_no=1, copy_source="you"))
    _refused(db_session, AdVersion(**here, version_no=0, copy_source="you"))
    _refused(db_session, AdVersion(**here, version_no=2, copy_source="somebody"))
    _refused(
        db_session,
        AdRender(workspace_id=ad.workspace_id, ad_version_id=version.id, size="huge", file_id=file_id),
    )
    _refused(db_session, AdPostText(ad_version_id=version.id, platform="myspace", body="Hi"))
    _refused(db_session, AdApproval(ad_version_id=version.id), AdApproval(ad_version_id=version.id))


@pytest.mark.tc("IT-DB-006")
def test_a_version_and_its_picture_stay_in_the_workspace_of_the_ad(db_session, model_factories):
    mine, theirs = (
        model_factories.AdFactory.create_sync(scene=SCENE, rendered_image_path=f"ads/{letter * 64}.png")
        for letter in "ab"
    )
    foreign_file = theirs.current_version.renders[0].file_id

    _refused(db_session, AdVersion(workspace_id=theirs.workspace_id, ad_id=mine.id, version_no=2, copy_source="you"))
    _refused(
        db_session,
        AdRender(
            workspace_id=mine.workspace_id,
            ad_version_id=mine.current_version_id,
            size="story",
            file_id=foreign_file,
        ),
    )


@pytest.mark.tc("API-AD-004")
def test_a_stored_version_cannot_be_changed(db_session, model_factories):
    version = model_factories.AdFactory.create_sync(scene=SCENE).current_version

    version.scene = {**SCENE, "headline": "Other words"}

    with pytest.raises(RuntimeError, match="never changes"):
        db_session.flush()


@pytest.fixture
def sessions(db_url):  # noqa: F811
    """Sessions that really commit, on a database of their own."""
    command.upgrade(_config(db_url), "head")
    engine = make_engine(db_url)
    yield make_sessionmaker(engine)
    engine.dispose()


def _saved_ad(sessions):
    with sessions() as session:
        factories.bind(session)
        try:
            ad = factories.AdFactory.create_sync(scene=SCENE)
            return factories.owner_of(ad.product.brand).id, ad.id
        finally:
            factories.bind(None)


@pytest.mark.tc("IT-DB-006")
def test_the_current_version_is_one_of_the_ads_own(sessions):
    (_, mine), (_, other) = _saved_ad(sessions), _saved_ad(sessions)

    with sessions() as session:
        session.get_one(Ad, mine).current_version_id = session.get_one(Ad, other).current_version_id
        with pytest.raises(IntegrityError):  # asked at the commit, so that an ad and its first version arrive together
            session.commit()


@pytest.mark.tc("API-AD-004")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
def test_of_two_edits_at_the_same_moment_one_is_refused(sessions, monkeypatch):
    user_id, ad_id = _saved_ad(sessions)
    both = threading.Barrier(2, timeout=20)
    answers = []

    def draw(self, scene):
        both.wait()  # both read version 1 before either saves
        digest = hashlib.sha256(scene["headline"].encode()).hexdigest()
        return Drawing(scene, StoredImage(f"ads/{digest}.png", "ad_render", "image/png", digest, 1, 1, 1), digest)

    def edit(words):
        with sessions() as session:
            service = AdService(request_units(session, lambda _: None), storage=None, providers=[], settings=None)
            try:
                answers.append(service.edit(user_id, ad_id, AdUpdate(headline=words)).headline)
            except ConflictError as exc:
                answers.append(str(exc))

    monkeypatch.setattr(AdService, "_draw", draw)
    with sessions() as holder:  # keeps both waiting until both have asked for the ad
        threads = [threading.Thread(target=edit, args=(words,)) for words in ("One", "Two")]
        holder.execute(select(Ad.id).where(Ad.id == ad_id).with_for_update())
        for thread in threads:
            thread.start()
        threading.Event().wait(1)
        holder.rollback()
        for thread in threads:
            thread.join(timeout=30)

    assert sorted(answers) in (sorted(["One", CHANGED_MEANWHILE]), sorted(["Two", CHANGED_MEANWHILE]))
    with sessions() as session:
        assert session.scalars(select(AdVersion.version_no).order_by(AdVersion.version_no)).all() == [1, 2]
