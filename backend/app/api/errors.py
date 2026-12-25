"""
Map service-layer exceptions to HTTP responses
==============================================
Routes may still catch manually; or rely on the global ``AppServiceError`` handler
registered in ``app.main`` for JSON consistent with ``HTTPException``.
"""

from fastapi import HTTPException

from app.core.exceptions import (
    AppServiceError,
    BadRequestError,
    ForbiddenError,
    ResourceNotFoundError,
    UnauthorizedError,
)


def http_exception_from_service(exc: AppServiceError) -> HTTPException:
    """Convert a service-layer exception to an appropriate HTTPException (default 400)."""
    if isinstance(exc, ResourceNotFoundError):
        return HTTPException(status_code=404, detail=exc.detail)
    if isinstance(exc, BadRequestError):
        return HTTPException(status_code=400, detail=exc.detail)
    if isinstance(exc, UnauthorizedError):
        return HTTPException(
            status_code=401,
            detail=exc.detail,
            headers={"WWW-Authenticate": "Bearer"},
        )
    if isinstance(exc, ForbiddenError):
        return HTTPException(status_code=403, detail=exc.detail)
    return HTTPException(status_code=400, detail=exc.detail)