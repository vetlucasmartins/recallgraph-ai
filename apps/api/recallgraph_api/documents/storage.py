from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

from recallgraph_api.settings import Settings


@dataclass(frozen=True, slots=True)
class StoredObject:
    content: bytes
    content_type: str


class ObjectStore(Protocol):
    def put_bytes(self, *, object_uri: str, content: bytes, content_type: str) -> None:
        raise NotImplementedError


class InMemoryObjectStore:
    def __init__(self) -> None:
        self.objects: dict[str, StoredObject] = {}

    def put_bytes(self, *, object_uri: str, content: bytes, content_type: str) -> None:
        self.objects[object_uri] = StoredObject(content=content, content_type=content_type)


class Boto3ObjectStore:
    def __init__(self, client: object) -> None:
        self._client = client

    @classmethod
    def from_settings(cls, settings: Settings) -> Boto3ObjectStore:
        import boto3

        client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
        )
        return cls(client)

    def put_bytes(self, *, object_uri: str, content: bytes, content_type: str) -> None:
        bucket, key = parse_s3_uri(object_uri)
        self._client.put_object(
            Bucket=bucket,
            Key=key,
            Body=content,
            ContentType=content_type,
        )


def parse_s3_uri(object_uri: str) -> tuple[str, str]:
    parsed = urlparse(object_uri)
    if parsed.scheme != "s3" or not parsed.netloc or not parsed.path.strip("/"):
        raise ValueError("object_uri must use s3://bucket/key format")
    return parsed.netloc, parsed.path.lstrip("/")

