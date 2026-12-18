"""Storage in an S3-compatible bucket (Cloudflare R2, AWS S3, moto in tests)."""

from app.storage.keys import check_key


class S3Storage:
    """Any S3-compatible service: Cloudflare R2, AWS S3, moto (the fake S3 server the CI test uses)."""

    def __init__(
        self,
        bucket: str,
        endpoint_url: str | None,
        access_key: str,
        secret_key: str,
        region: str = "auto",
    ) -> None:
        """Connect to the bucket; boto3 is imported only here."""
        import boto3  # imported here so local development never needs a bucket
        from botocore.config import Config

        self.bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            config=Config(signature_version="s3v4", retries={"max_attempts": 3}, connect_timeout=5, read_timeout=15),
        )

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
        from botocore.exceptions import ClientError

        try:
            self._client.head_object(Bucket=self.bucket, Key=check_key(key))
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return False
            raise
        return True

    def delete(self, key: str) -> None:
        """Delete the key from the bucket."""
        self._client.delete_object(Bucket=self.bucket, Key=check_key(key))
