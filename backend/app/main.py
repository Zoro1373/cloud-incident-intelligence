"""FastAPI Application Entrypoint for Cloud Infrastructure Incident Intelligence.

Configures CORS, Request ID tracking, structured logging, and mounts the v1 API router.
"""

from contextlib import asynccontextmanager
import uuid
from typing import Any, AsyncIterator, Dict
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

import backend.app.db.models  # noqa: F401 - register all ORM models on Base.metadata
from backend.app.core.config import settings
from backend.app.core.logging import setup_logging
from backend.app.api.v1.router import api_router
from backend.app.api.websocket import ws_router
from backend.app.db.session import init_db

# Initialize structured logging
logger = setup_logging(settings.LOG_LEVEL)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware attaching a unique X-Request-ID header to every request/response cycle."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Bootstrap SQLite tables automatically for local dev environments."""
    if "sqlite" in settings.DATABASE_URL:
        await init_db()
    yield


def create_app() -> FastAPI:
    """Application factory for FastAPI backend."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description="Autonomous Cloud Infrastructure Incident Intelligence & Recovery API",
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        docs_url=f"{settings.API_V1_STR}/docs",
        redoc_url=f"{settings.API_V1_STR}/redoc",
        lifespan=lifespan,
    )

    # Add middlewares
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    # Mount API v1 router and WebSocket streaming router
    app.include_router(api_router, prefix=settings.API_V1_STR)
    app.include_router(ws_router)

    @app.get("/", tags=["root"])
    async def root() -> Dict[str, Any]:
        """Root endpoint redirecting / describing the service."""
        return {
            "name": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "docs_url": f"{settings.API_V1_STR}/docs",
            "health_url": f"{settings.API_V1_STR}/health",
        }

    return app


app = create_app()

