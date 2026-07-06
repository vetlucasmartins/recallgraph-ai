from functools import lru_cache
from typing import Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven runtime settings for the local platform foundation."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "RecallGraph AI API"
    app_env: str = "local"
    database_url: str = (
        "postgresql+asyncpg://recallgraph:recallgraph@localhost:5432/recallgraph"
    )
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key_id: str = "recallgraph-local"
    s3_secret_access_key: str = "recallgraph-local-key"
    s3_bucket_raw: str = "recallgraph-raw"
    dependency_timeout_seconds: float = Field(default=2.0, gt=0, le=30)

    @field_validator(
        "app_name",
        "app_env",
        "database_url",
        "redis_url",
        "s3_endpoint",
        "s3_access_key_id",
        "s3_secret_access_key",
        "s3_bucket_raw",
        mode="before",
    )
    @classmethod
    def reject_blank_strings(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            raise ValueError("must not be blank")
        return value

    @model_validator(mode="after")
    def validate_local_endpoints(self) -> Self:
        if not self.database_url.startswith(("postgresql://", "postgresql+asyncpg://")):
            raise ValueError("DATABASE_URL must use a PostgreSQL scheme")
        if not self.redis_url.startswith("redis://"):
            raise ValueError("REDIS_URL must use a Redis scheme")
        if not self.s3_endpoint.startswith(("http://", "https://")):
            raise ValueError("S3_ENDPOINT must be an HTTP(S) URL")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
