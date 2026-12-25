"""
Domain / service-layer expected exceptions
==========================================
Raised from services and converted to HTTPException at routes or a single entry point,
keeping business logic free of FastAPI imports.
"""


class AppServiceError(Exception):
    """Base class for service-layer business errors."""

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class ResourceNotFoundError(AppServiceError):
    """Resource missing or not accessible to the current subject (404 wording decided at route)."""


class BadRequestError(AppServiceError):
    """Invalid parameters or state (HTTP 400)."""


class UnauthorizedError(AppServiceError):
    """Not authenticated or invalid credentials (HTTP 401)."""


class ForbiddenError(AppServiceError):
    """Authenticated but not allowed to act on this resource (HTTP 403)."""