from fastapi import FastAPI

from recallgraph_api.api.health import router as health_router
from recallgraph_api.api.investigations import router as investigations_router
from recallgraph_api.api.rag import router as rag_router
from recallgraph_api.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)
    app.include_router(health_router)
    app.include_router(rag_router)
    app.include_router(investigations_router)
    return app


app = create_app()
