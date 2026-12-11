from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api import api_router
from src.core.config import settings
from src.core.exceptions import register_exception_handlers
from src.core.health import router as health_router
from src.core.lifespan import lifespan
from src.core.logging import setup_logging
from src.core.middleware import RequestLogMiddleware


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(
        title=settings.APP_NAME,
        lifespan=lifespan,
        # API docs are closed in production.
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLogMiddleware)  # added last, runs first

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)
    if not settings.is_production:  # nginx serves media in production
        app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR), name="media")
    return app


app = create_app()
