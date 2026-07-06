import asyncio
from dataclasses import dataclass

import boto3
from botocore.config import Config
from redis.asyncio import Redis
from sqlalchemy import text

from recallgraph_api.database import create_engine
from recallgraph_api.settings import Settings


@dataclass(frozen=True, slots=True)
class DependencyCheck:
    name: str
    ok: bool
    detail: str


async def check_database(settings: Settings) -> DependencyCheck:
    engine = create_engine(settings)
    try:
        async with engine.connect() as connection:
            await connection.execute(text("select 1"))
        return DependencyCheck(name="database", ok=True, detail="reachable")
    except Exception as exc:  # pragma: no cover - concrete driver errors vary by runtime.
        return DependencyCheck(name="database", ok=False, detail=exc.__class__.__name__)
    finally:
        await engine.dispose()


async def check_redis(settings: Settings) -> DependencyCheck:
    client = Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=settings.dependency_timeout_seconds,
        socket_timeout=settings.dependency_timeout_seconds,
    )
    try:
        await client.ping()
        return DependencyCheck(name="redis", ok=True, detail="reachable")
    except Exception as exc:  # pragma: no cover - concrete driver errors vary by runtime.
        return DependencyCheck(name="redis", ok=False, detail=exc.__class__.__name__)
    finally:
        await client.aclose()


async def check_object_storage(settings: Settings) -> DependencyCheck:
    def head_bucket() -> None:
        client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            config=Config(
                connect_timeout=settings.dependency_timeout_seconds,
                read_timeout=settings.dependency_timeout_seconds,
                retries={"max_attempts": 1},
                s3={"addressing_style": "path"},
            ),
        )
        client.head_bucket(Bucket=settings.s3_bucket_raw)

    try:
        await asyncio.to_thread(head_bucket)
        return DependencyCheck(name="object_storage", ok=True, detail="bucket reachable")
    except Exception as exc:  # pragma: no cover - concrete SDK errors vary by runtime.
        return DependencyCheck(name="object_storage", ok=False, detail=exc.__class__.__name__)


async def check_dependencies(settings: Settings) -> list[DependencyCheck]:
    return list(
        await asyncio.gather(
            check_database(settings),
            check_redis(settings),
            check_object_storage(settings),
        )
    )
