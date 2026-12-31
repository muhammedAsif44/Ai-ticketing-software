"""Private file storage: S3 (or SeaweedFS locally), or memory in tests.

Files are never public. The API hands out a link that works for a short
time, and only after it has checked the person may see the file.
"""

from functools import lru_cache
from typing import TYPE_CHECKING, Protocol
from urllib.parse import quote

import boto3
from botocore.config import Config

from app.core.config import get_settings

if TYPE_CHECKING:
    # Type hints only (dev dependency boto3-stubs); not needed at run time.
    from mypy_boto3_s3 import S3Client


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    def download_url(
        self, key: str, file_name: str, content_type: str, seconds: int
    ) -> str: ...


def _disposition(file_name: str) -> str:
    """Always download, never open in the browser, keeping the real name."""
    plain = file_name.encode("ascii", "replace").decode().replace('"', "")
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(file_name)}"


class S3Storage:
    def __init__(self) -> None:
        settings = get_settings()
        self.bucket = settings.s3_bucket

        def client(endpoint: str | None) -> "S3Client":
            # Only the S3 stubs are installed, so other services look unknown.
            return boto3.client(  # pyright: ignore[reportUnknownMemberType]
                "s3",
                endpoint_url=endpoint,
                region_name=settings.s3_region,
                aws_access_key_id=settings.s3_access_key,
                aws_secret_access_key=settings.s3_secret_key,
                config=Config(
                    signature_version="s3v4", s3={"addressing_style": "path"}
                ),
            )

        self.client = client(settings.s3_endpoint_url)
        # A link's signature covers the host name, so links are signed for the
        # address the browser will use. Signing needs no network call.
        self.signer = (
            client(settings.s3_public_url) if settings.s3_public_url else self.client
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=key, Body=data, ContentType=content_type
        )

    def download_url(
        self, key: str, file_name: str, content_type: str, seconds: int
    ) -> str:
        return self.signer.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self.bucket,
                "Key": key,
                "ResponseContentType": content_type,
                "ResponseContentDisposition": _disposition(file_name),
            },
            ExpiresIn=seconds,
        )


class MemoryStorage:
    """For tests: keeps files in a dict."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = (data, content_type)

    def download_url(
        self, key: str, file_name: str, content_type: str, seconds: int
    ) -> str:
        return f"memory://{key}?expires={seconds}&name={quote(file_name)}"


@lru_cache
def get_storage() -> Storage:
    return S3Storage()
