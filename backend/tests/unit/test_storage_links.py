"""Signed picture addresses, path-style addressing and the settings around them (P7-01)."""

from urllib.parse import parse_qs, urlsplit

import pytest

from app.core.config import Settings
from app.core.security_policy import app_csp
from app.storage import LocalStorage, S3Storage, build_storage

KEY = "products/" + "a" * 64 + ".jpg"
ENDPOINT = "https://ref.storage.supabase.co/storage/v1/s3"
BUCKET = dict(
    storage_backend="s3",
    s3_bucket="photos",
    s3_endpoint_url=ENDPOINT,
    s3_access_key_id="k",
    s3_secret_access_key="s3cr",
)
ONLINE = dict(
    app_env="production",
    admin_emails="",
    frontend_origin="https://a.example.com",
    database_url="postgresql://u:strong@db.example.com/x",
)


def settings(**values):
    return Settings(_env_file=None, **values)


@pytest.mark.tc("IT-STOR-001")
def test_a_signed_address_names_one_key_for_five_minutes_and_not_the_secret():
    address = urlsplit(build_storage(settings(**BUCKET), None).link(KEY))

    assert f"{address.scheme}://{address.netloc}{address.path}" == f"{ENDPOINT}/photos/{KEY}"
    assert parse_qs(address.query)["X-Amz-Expires"] == ["300"]
    assert "s3cr" not in address.query


@pytest.mark.tc("IT-STOR-001")
def test_the_bucket_moves_to_the_host_name_without_path_style():
    chosen = settings(**{**BUCKET, "s3_endpoint_url": "https://s3.example.com"}, s3_path_style=False)

    address = urlsplit(build_storage(chosen, None).link(KEY))

    assert (address.netloc, address.path) == ("photos.s3.example.com", f"/{KEY}")
    assert chosen.storage.image_origin == "https://photos.s3.example.com"


@pytest.mark.tc("SEC-INJ-005")
def test_an_unsafe_key_gets_no_address():
    with pytest.raises(ValueError, match="unsafe storage key"):
        build_storage(settings(**BUCKET), None).link("../secrets.txt")


@pytest.mark.tc("IT-STOR-001")
def test_only_a_bucket_with_an_endpoint_gives_addresses(tmp_path):
    assert LocalStorage(tmp_path).link(KEY) is None
    assert S3Storage("photos", None, "k", "s", region="us-east-1").link(KEY) is None


@pytest.mark.tc("SEC-HDR-001")
def test_the_image_policy_allows_the_bucket_only_when_it_is_used():
    assert settings(**BUCKET).storage.image_origin == "https://ref.storage.supabase.co"
    assert settings(**{**BUCKET, "storage_backend": "local"}).storage.image_origin == ""
    assert "img-src 'self' data: blob: https://ref.storage.supabase.co;" in app_csp(
        None, settings(**BUCKET).storage.image_origin
    )
    assert "img-src 'self' data: blob:;" in app_csp(None)


@pytest.mark.tc("SEC-CFG-001")
def test_production_refuses_the_database_storage_once_a_bucket_is_set():
    problems = settings(**ONLINE, **{**BUCKET, "storage_backend": "database"}).production_problems()

    assert [problem for problem in problems if "STORAGE_BACKEND must be s3" in problem]
    assert settings(**ONLINE, **BUCKET).production_problems() == []
