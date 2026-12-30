from fastapi import FastAPI
from fastapi.routing import APIRoute

from app.api.errors import install_error_handlers
from app.api.middleware import RequestGuard
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging


def _operation_id(route: APIRoute) -> str:
    return f"{route.tags[0]}_{route.name}".replace(" ", "_") if route.tags else route.name


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    public_docs = not settings.is_production
    app = FastAPI(
        title="CardMetric API",
        version="1.0.0",
        docs_url="/api/docs" if public_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if public_docs else None,
        generate_unique_id_function=_operation_id,
    )
    install_error_handlers(app)
    app.include_router(api_router)
    app.add_middleware(RequestGuard)
    return app


app = create_app()
