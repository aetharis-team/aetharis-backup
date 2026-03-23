"""Debug endpoints -- development only."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from backend.core.config import get_settings
from backend.core.deps import get_current_user
from backend.core.exceptions import NotFoundError

if TYPE_CHECKING:
    from backend.core.models import User

router = APIRouter(prefix="/debug", tags=["debug"])

logger = logging.getLogger(__name__)


class ClientError(BaseModel):
    """Client-side error report from the frontend."""

    message: str = Field(max_length=500)
    source: str | None = Field(default=None, max_length=500)
    lineno: int | None = None
    colno: int | None = None
    stack: str | None = Field(default=None, max_length=2000)
    type: str = Field(max_length=50)  # "error" | "unhandledrejection"
    timestamp: str = Field(max_length=100)
    url: str = Field(max_length=500)
    userAgent: str = Field(max_length=500)


@router.post("/client-errors", status_code=204)
async def receive_client_error(
    error: ClientError,
    request: Request,
    user: User = Depends(get_current_user),
) -> None:
    """Receive and log frontend errors. Disabled in production."""
    settings = get_settings()
    if settings.app_env == "production":
        raise NotFoundError("Not found")

    correlation_id = getattr(request.state, "correlation_id", None)

    def _sanitize(value: str) -> str:
        """Strip newlines to prevent log injection."""
        return value.replace("\n", " ").replace("\r", " ")

    logger.warning(
        "[CLIENT %s] %s at %s (line %s:%s) correlation_id=%s | stack=%s",
        _sanitize(error.type).upper(),
        _sanitize(error.message),
        _sanitize(error.url),
        error.lineno,
        error.colno,
        correlation_id,
        _sanitize(error.stack) if error.stack else "(no stack trace)",
    )
