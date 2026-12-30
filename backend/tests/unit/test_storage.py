"""The same behaviour is required of every storage backend.

The S3 case runs only when S3_TEST_* is set (CI starts a moto S3 server).
"""

import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import Settings
from app.storage import LocalStorage, S3Storage, build_storage
from app.storage.keys import check_key


def _backends(tmp_path):
    yield "local", LocalStorage(tmp_path)
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.db.models import StoredFile
    from app.storage import DatabaseStorage

    engine = create_engine(f"sqlite:///{tmp_path}/files.db")
    StoredFile.__table__.create(engine)
    yield "database", DatabaseStorage(sessionmaker(bind=engine, expire_on_commit=False))
    if os.environ.get("S3_TEST_ENDPOINT"):
        yield (
            "s3",
            S3Storage(
                bucket=os.environ["S3_TEST_BUCKET"],
                endpoint_url=os.environ["S3_TEST_ENDPOINT"],
                access_key=os.environ["S3_TEST_KEY"],
                secret_key=os.environ["S3_TEST_SECRET"],
                region="us-east-1",
            ),
        )


@pytest.fixture(params=["local", "database", "s3"])
def storage(request, tmp_path):
    found = dict(_backends(tmp_path))
    if request.param not in found:
        pytest.skip("S3_TEST_ENDPOINT is not set")
    return found[request.param]


def key():
    return f"products/{uuid.uuid4().hex}.jpg"


@pytest.mark.tc("IT-STOR-001")
def test_put_then_get_returns_the_same_bytes(storage):
    k = key()
    storage.put(k, b"\xff\xd8photo", "image/jpeg")
    assert storage.exists(k)
    assert storage.get(k) == b"\xff\xd8photo"


@pytest.mark.tc("IT-STOR-001")
def test_missing_key_is_absent_not_an_error(storage):
    k = key()
    assert not storage.exists(k)
    assert storage.get(k) is None


@pytest.mark.tc("IT-STOR-001")
def test_delete_removes_and_is_repeatable(storage):
    k = key()
    storage.put(k, b"x", "image/jpeg")
    storage.delete(k)
    storage.delete(k)
    assert not storage.exists(k)


@pytest.mark.tc("IT-STOR-003")
def test_local_storage_leaves_no_temp_files(tmp_path):
    LocalStorage(tmp_path).put("brands/a.png", b"1", "image/png")
    assert [p.name for p in (tmp_path / "brands").iterdir()] == ["a.png"]


@pytest.mark.parametrize("bad", ["../x.jpg", "/etc/passwd", "products/../../x", "a\\b.jpg", "x.jpg", "products/"])
@pytest.mark.tc("SEC-INJ-005")
def test_unsafe_keys_are_refused(bad):
    with pytest.raises(ValueError, match="unsafe storage key"):
        check_key(bad)


@pytest.mark.tc("IT-STOR-001")
def test_putting_the_same_key_again_replaces_the_bytes(storage):
    k = key()
    storage.put(k, b"one", "image/jpeg")
    storage.put(k, b"two", "image/jpeg")
    assert storage.get(k) == b"two"


@pytest.mark.tc("UT-CFG-001")
def test_settings_choose_the_backend(tmp_path):
    from sqlalchemy.orm import sessionmaker

    from app.storage import DatabaseStorage

    local = Settings(_env_file=None, upload_dir=str(tmp_path))
    assert isinstance(build_storage(local, sessionmaker()), LocalStorage)
    database = Settings(_env_file=None, storage_backend="database")
    assert isinstance(build_storage(database, sessionmaker()), DatabaseStorage)


@pytest.mark.tc("SEC-CFG-001")
def test_production_requires_a_bucket():
    base = dict(
        app_env="production",
        admin_emails="",
        frontend_origin="https://a.example.com",
        database_url="postgresql://u:strong@db.example.com/x",
    )
    assert any("STORAGE_BACKEND" in p for p in Settings(_env_file=None, **base).production_problems())
    assert Settings(_env_file=None, storage_backend="database", **base).production_problems() == []
    s3 = Settings(_env_file=None, storage_backend="s3", **base)
    assert any("S3_BUCKET" in p for p in s3.production_problems())
    full = Settings(
        _env_file=None, storage_backend="s3", s3_bucket="b", s3_access_key_id="k", s3_secret_access_key="s", **base
    )
    assert full.production_problems() == []


@pytest.mark.tc("API-HEALTH-001")
def test_a_reachable_storage_passes_its_check(storage):
    storage.check()


@pytest.mark.tc("API-HEALTH-001")
def test_a_storage_that_cannot_be_used_says_so(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.storage import DatabaseStorage, StorageUnavailableError

    in_the_way = tmp_path / "a-file"
    in_the_way.write_text("not a folder")
    no_table = DatabaseStorage(sessionmaker(bind=create_engine("sqlite://")))
    nobody_listens = S3Storage("b", "http://127.0.0.1:9", "k", "s", region="us-east-1")

    for broken in (LocalStorage(in_the_way), no_table, nobody_listens):
        with pytest.raises(StorageUnavailableError):
            broken.check()


@pytest.mark.tc("IT-STOR-002")
def test_a_folder_lists_its_objects_with_age_and_size(storage):
    folder = f"t{uuid.uuid4().hex}"
    start = datetime.now(UTC) - timedelta(seconds=2)  # S3 keeps whole seconds
    assert list(storage.objects(folder)) == []
    for name in ("a.jpg", "b.jpg"):
        storage.put(f"{folder}/{name}", b"12345", "image/jpeg")
    storage.put(f"{folder}x/c.jpg", b"1", "image/jpeg")  # a folder whose name starts the same

    found = sorted(storage.objects(folder), key=lambda one: one.key)

    assert [(one.key, one.size_bytes) for one in found] == [(f"{folder}/a.jpg", 5), (f"{folder}/b.jpg", 5)]
    assert all(start <= one.stored_at <= datetime.now(UTC) + timedelta(seconds=2) for one in found)
    assert storage.stored_at(f"{folder}/a.jpg") == found[0].stored_at
    assert storage.stored_at(f"{folder}/missing.jpg") is None


@pytest.mark.tc("IT-STOR-002")
def test_only_an_object_older_than_the_moment_is_deleted(storage):
    k = key()
    storage.put(k, b"x", "image/jpeg")

    assert storage.delete_older(k, datetime.now(UTC) - timedelta(hours=1)) is False
    assert storage.exists(k)
    assert storage.delete_older(k, datetime.now(UTC) + timedelta(hours=1)) is True
    assert not storage.exists(k)
    assert storage.delete_older(k, datetime.now(UTC) + timedelta(hours=1)) is False
