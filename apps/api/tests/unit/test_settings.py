import pytest
from pydantic import ValidationError

from recallgraph_api.settings import Settings


def test_settings_load_default_local_values() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_env == "local"
    assert settings.database_url.startswith("postgresql+asyncpg://")
    assert settings.redis_url.startswith("redis://")
    assert settings.s3_bucket_raw == "recallgraph-raw"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("database_url", ""),
        ("redis_url", ""),
        ("s3_endpoint", ""),
        ("s3_bucket_raw", ""),
    ],
)
def test_settings_reject_blank_required_values(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("database_url", "sqlite:///local.db"),
        ("redis_url", "http://localhost:6379"),
        ("s3_endpoint", "minio:9000"),
    ],
)
def test_settings_validate_endpoint_schemes(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: value})
