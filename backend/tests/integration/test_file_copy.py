"""Copying the pictures from the database to a bucket (P7-01): every byte, once, and nothing removed."""

import hashlib
import os
import uuid

import boto3
import httpx
import pytest
from sqlalchemy import select

from app import cli
from app.core.config import Settings
from app.db.models import File
from app.db.session import Base, make_engine, make_sessionmaker
from app.services.file_copy import FileCopy
from app.services.uow import UnitOfWork
from app.storage import DatabaseStorage, LocalStorage, S3Storage
from tests.integration.test_files import png


class Bucket(LocalStorage):
    """A stand-in for the bucket that counts what is written to it."""

    writes = 0

    def put(self, key, data, content_type=""):
        self.writes += 1
        super().put(key, data, content_type)


@pytest.fixture
def database(tmp_path):
    """The address of a database file with every table."""
    url = f"sqlite:///{tmp_path / 'copy.db'}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    return url


@pytest.fixture
def sessions(database):
    engine = make_engine(database)
    yield make_sessionmaker(engine)
    engine.dispose()


@pytest.fixture
def source(sessions):
    return DatabaseStorage(sessions)


@pytest.fixture
def bucket(tmp_path):
    return Bucket(tmp_path / "bucket")


@pytest.fixture
def copy(sessions, source, bucket):
    return FileCopy(lambda: UnitOfWork(sessions), source, bucket)


def _store(source, data, folder="products"):
    key = f"{folder}/{hashlib.sha256(data).hexdigest()}.png"
    source.put(key, data, "image/png")
    return key


@pytest.mark.tc("IT-STOR-001", "IT-STOR-004")
def test_every_picture_is_copied_once_and_stays_in_the_database(copy, source, bucket):
    pictures = {
        _store(source, png((shade, 0, 0)), folder): png((shade, 0, 0))
        for shade, folder in ((1, "products"), (2, "ads"))
    }

    first, second = copy.run(), copy.run()

    assert (first.copied, first.present, first.complete) == (2, 0, True)
    assert (second.copied, second.present, second.complete) == (0, 2, True)
    assert bucket.writes == 2
    assert {key: bucket.get(key) for key in pictures} == pictures
    assert {key: source.get(key) for key in pictures} == pictures


@pytest.mark.tc("IT-STOR-001", "IT-STOR-004")
def test_a_wrong_copy_in_the_bucket_is_replaced(copy, source, bucket):
    key = _store(source, png())
    bucket.put(key, b"half a pict", "image/png")

    assert copy.run().copied == 1
    assert bucket.get(key) == png()


@pytest.mark.tc("IT-STOR-001", "IT-STOR-004")
def test_bytes_that_do_not_match_their_name_are_reported_and_not_copied(copy, source, bucket):
    damaged = _store(source, png())
    source.put(damaged, b"other bytes", "image/png")
    healthy = _store(source, png((1, 2, 3)))

    report = copy.run()

    assert (report.damaged, report.copied, report.complete) == ([damaged], 1, False)
    assert not bucket.exists(damaged)
    assert bucket.exists(healthy)


@pytest.mark.tc("IT-STOR-001", "IT-STOR-004")
def test_a_copy_that_reads_back_differently_is_reported(copy, source, bucket, monkeypatch):
    key = _store(source, png())
    monkeypatch.setattr(bucket, "get", lambda _: b"cut short")

    report = copy.run()

    assert (report.unverified, report.copied, report.complete) == ([key], 0, False)


@pytest.mark.tc("IT-STOR-001")
def test_empty_facts_of_old_rows_are_filled_and_known_ones_stay(copy, source, sessions):
    data = png(size=(800, 600))
    key = _store(source, data)
    with sessions() as db:
        db.add(File(kind="product_photo", storage_key=key, mime_type="image/png", width=5))
        db.commit()

    assert (copy.run().described, copy.run().described) == (1, 0)
    with sessions() as db:
        row = db.scalars(select(File)).one()
    assert (row.sha256, row.byte_size, row.width, row.height) == (hashlib.sha256(data).hexdigest(), len(data), 5, 600)


@pytest.mark.tc("IT-STOR-001")
def test_the_command_needs_a_bucket(database, monkeypatch, capsys):
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None, database_url=database))

    assert cli.main(["copy-files"]) == 1
    assert "S3_BUCKET" in capsys.readouterr().err


@pytest.mark.tc("IT-STOR-001")
def test_the_command_says_what_it_did_and_fails_when_something_is_missing(
    database, source, bucket, monkeypatch, capsys
):
    settings = Settings(
        _env_file=None, database_url=database, s3_bucket="b", s3_access_key_id="k", s3_secret_access_key="s"
    )
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "build_bucket", lambda _: bucket)
    key = _store(source, png())

    assert cli.main(["copy-files"]) == 0
    assert "Copied 1 pictures, 0 were there already" in capsys.readouterr().out
    source.put(key, b"other bytes", "image/png")
    assert cli.main(["copy-files"]) == 1
    assert key in capsys.readouterr().err


@pytest.mark.enable_socket
@pytest.mark.skipif(not os.environ.get("S3_TEST_ENDPOINT"), reason="S3_TEST_ENDPOINT is not set")
@pytest.mark.tc("IT-STOR-001")
def test_a_copied_picture_opens_from_its_signed_address(sessions, source):
    """Against the real S3 protocol, in a bucket of its own."""
    account = (os.environ["S3_TEST_ENDPOINT"], os.environ["S3_TEST_KEY"], os.environ["S3_TEST_SECRET"], "us-east-1")
    endpoint, key_id, secret, region = account
    name = f"copy-{uuid.uuid4().hex}"
    boto3.client(
        "s3", endpoint_url=endpoint, aws_access_key_id=key_id, aws_secret_access_key=secret, region_name=region
    ).create_bucket(Bucket=name)
    target = S3Storage(name, *account)
    key = _store(source, png())

    assert FileCopy(lambda: UnitOfWork(sessions), source, target).run().copied == 1

    answer = httpx.get(target.link(key))
    assert (answer.status_code, answer.content, answer.headers["content-type"]) == (200, png(), "image/png")
