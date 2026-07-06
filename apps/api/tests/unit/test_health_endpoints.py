from fastapi.testclient import TestClient

from recallgraph_api.health import DependencyCheck
from recallgraph_api.main import create_app


def test_live_health_endpoint_returns_api_status() -> None:
    client = TestClient(create_app())

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "live"


def test_dependency_health_endpoint_returns_ready(monkeypatch) -> None:
    async def healthy_dependencies(_settings):
        return [
            DependencyCheck("database", True, "reachable"),
            DependencyCheck("redis", True, "reachable"),
            DependencyCheck("object_storage", True, "bucket reachable"),
        ]

    monkeypatch.setattr("recallgraph_api.api.health.check_dependencies", healthy_dependencies)
    client = TestClient(create_app())

    response = client.get("/health/dependencies")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "dependencies": {
            "database": {"ok": True, "detail": "reachable"},
            "redis": {"ok": True, "detail": "reachable"},
            "object_storage": {"ok": True, "detail": "bucket reachable"},
        },
    }


def test_dependency_health_endpoint_returns_degraded(monkeypatch) -> None:
    async def unhealthy_dependencies(_settings):
        return [
            DependencyCheck("database", True, "reachable"),
            DependencyCheck("redis", False, "ConnectionError"),
            DependencyCheck("object_storage", True, "bucket reachable"),
        ]

    monkeypatch.setattr("recallgraph_api.api.health.check_dependencies", unhealthy_dependencies)
    client = TestClient(create_app())

    response = client.get("/health/dependencies")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["dependencies"]["redis"] == {"ok": False, "detail": "ConnectionError"}
