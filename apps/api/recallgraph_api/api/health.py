from fastapi import APIRouter, Response, status

from recallgraph_api.health import check_dependencies
from recallgraph_api.settings import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def live() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "live",
        "service": settings.app_name,
        "environment": settings.app_env,
    }


@router.get("/health/dependencies")
async def dependencies(response: Response) -> dict[str, object]:
    settings = get_settings()
    checks = await check_dependencies(settings)
    all_ok = all(check.ok for check in checks)

    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if all_ok else "degraded",
        "dependencies": {
            check.name: {
                "ok": check.ok,
                "detail": check.detail,
            }
            for check in checks
        },
    }
