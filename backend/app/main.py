"""
Application entry point
=======================
1. Create app + CORS + routes
2. Lifespan startup: MinIO, Alembic migrations
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.api.api_v1.api import api_router
from app.api.errors import http_exception_from_service
from app.core.config import settings
from app.core.exceptions import AppServiceError
from app.core.minio import init_minio
from app.startup.migrate import DatabaseMigrator

# Log format for debugging: time, module, level, message
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


# uvicorn app.main:app --reload
# docker compose -f docker-compose.infra.yml down -v
# docker compose -f docker-compose.infra.yml up -d
@asynccontextmanager
async def lifespan(app: FastAPI):
    """1. Startup: MinIO + migrations  2. Shutdown: no extra cleanup"""
    init_minio()
    migrator = DatabaseMigrator(settings.get_database_url)
    migrator.run_migrations()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    # JWT uses Authorization header, not cookies; credentials=True with allow_origins=["*"] can break browsers/middleware
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.exception_handler(AppServiceError)
async def app_service_error_handler(
    request: Request, exc: AppServiceError
) -> JSONResponse:
    """Map AppServiceError to JSON with the same shape as HTTPException."""
    http_exc = http_exception_from_service(exc)
    headers = dict(http_exc.headers) if http_exc.headers else None
    return JSONResponse(
        status_code=http_exc.status_code,
        content={"detail": http_exc.detail},
        headers=headers,
    )


@app.get("/")
def root(request: Request):
    """Browser GET / → redirect to /docs; otherwise JSON (for curl)."""
    accept = request.headers.get("accept") or ""
    if "text/html" in accept and "application/json" not in accept:
        return RedirectResponse(url="/docs", status_code=307)
    return {"message": "Welcome to RAG Web UI API"}


@app.get("/api/health")
async def health_check():
    """Liveness probe and version."""
    return {
        "status": "healthy",
        "version": settings.VERSION,
    }