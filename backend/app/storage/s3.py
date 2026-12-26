"""Storage in an S3-compatible bucket (Supabase Storage online, moto in tests; ADR 0014)."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.storage.errors import StorageUnavailableError
from app.storage.keys import check_key
from app.storage.objects import StoredObject

LINK_SECONDS = 300
"""How long a signed address works. Whoever has it can read that one picture until then, signed in or not."""


@dataclass
class S3Storage:
    """Any S3-compatible service: Supabase Storage, Cloudflare R2, AWS S3 or moto (the S3 server of the tests).

    `endpoint_url` None means AWS. `path_style` True puts the bucket in the path (host/bucket/key), which Supabase
    Storage needs; False puts it in the host name (bucket.host/key).
    """

    bucket: str
    endpoint_url: str | None
    access_key: str = field(repr=False)
    secret_key: str = field(repr=False)
    region: str = "auto"
    path_style: bool = True

    def __post_init__(self) -> None:
        """Connect to the bucket; boto3 is imported only here."""
        import boto3  # imported here so local development never needs a bucket
        from botocore.config import Config

        account = {
            "endpoint_url": self.endpoint_url,
            "aws_access_key_id": self.access_key,
            "aws_secret_access_key": self.secret_key,
            "region_name": self.region,
        }
        addressing = {"addressing_style": "path" if self.path_style else "virtual"}
        patient = Config(
            signature_version="s3v4", s3=addressing, retries={"max_attempts": 3}, connect_timeout=5, read_timeout=15
        )
        self._client = boto3.client("s3", **account, config=patient)
        # The readiness check must answer within seconds, also when the bucket does not.
        quick = Config(
            signature_version="s3v4",
            s3=addressing,
            retries={"total_max_attempts": 1},
            connect_timeout=3,
            read_timeout=5,
        )
        self._probe = boto3.client("s3", **account, config=quick)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        """Upload the bytes under the key."""
        self._client.put_object(Bucket=self.bucket, Key=check_key(key), Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes | None:
        """Download the bytes for the key, or None when it does not exist."""
        from botocore.exceptions import ClientError

        try:
            data: bytes = self._client.get_object(Bucket=self.bucket, Key=check_key(key))["Body"].read()
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return None
            raise
        return data

    def exists(self, key: str) -> bool:
        """True when the key exists in the bucket."""
        return self.stored_at(key) is not None

    def delete(self, key: str) -> None:
        """Delete the key from the bucket."""
        self._client.delete_object(Bucket=self.bucket, Key=check_key(key))

    def objects(self, folder: str) -> Iterator[StoredObject]:
        """Every object of the folder, asked for page by page."""
        pages = self._client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=f"{folder}/")
        for page in pages:
            for found in page.get("Contents", []):
                yield StoredObject(found["Key"], found["LastModified"].astimezone(UTC), found["Size"])

    def stored_at(self, key: str) -> datetime | None:
        """When the object was last written, or None."""
        from botocore.exceptions import ClientError

        try:
            found = self._client.head_object(Bucket=self.bucket, Key=check_key(key))
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return None
            raise
        stored_at: datetime = found["LastModified"]
        return stored_at.astimezone(UTC)

    def delete_older(self, key: str, before: datetime) -> bool:
        """Remove the object if it was written before the moment; asked right before, as S3 has no such delete."""
        stored_at = self.stored_at(key)
        if stored_at is None or stored_at >= before:
            return False
        self.delete(key)
        return True

    def link(self, key: str) -> str | None:
        """An address signed for this one key, valid for LINK_SECONDS; made here, without asking the bucket.

        None without an endpoint: the page's image policy then has no host to allow (StorageSettings.image_origin).
        """
        if self.endpoint_url is None:
            return None
        wanted = {"Bucket": self.bucket, "Key": check_key(key)}
        address: str = self._client.generate_presigned_url("get_object", Params=wanted, ExpiresIn=LINK_SECONDS)
        return address

    def check(self) -> None:
        """Raise StorageUnavailableError unless the bucket exists and lets this app in."""
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            self._probe.head_bucket(Bucket=self.bucket)
        except (BotoCoreError, ClientError) as exc:
            raise StorageUnavailableError("the bucket does not answer or refuses access") from exc
