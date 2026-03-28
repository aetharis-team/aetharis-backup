"""Tier enforcement middleware: module access control and usage quotas."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from fastapi import Request

from fastapi import Response
from jwt.exceptions import PyJWTError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from backend.core.base_module import ModuleTier
from backend.core.config import get_settings
from backend.core.correlation import correlation_id_var
from backend.core.quotas import resolve_module_subpath
from backend.core.security import decode_token

if TYPE_CHECKING:
    from backend.core.module_registry import ModuleRegistry
    from backend.core.usage import UsageTracker

logger = logging.getLogger(__name__)


class TierEnforcementMiddleware(BaseHTTPMiddleware):
    """Enforce module tier access and usage quotas at the middleware level."""

    def __init__(
        self,
        app: Any,
        *,
        registry: ModuleRegistry,
        secret_key: str | None = None,
        usage_tracker: UsageTracker | None = None,
        api_key_resolver: Callable[[str], Awaitable[tuple[str, str] | None]] | None = None,
    ) -> None:
        super().__init__(app)
        self._registry = registry
        self._secret_key = secret_key or get_settings().secret_key
        self._usage_tracker = usage_tracker
        self._api_key_resolver = api_key_resolver

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method == "OPTIONS":
            return await call_next(request)

        resolved = resolve_module_subpath(request.url.path)
        if resolved is None:
            return await call_next(request)
        module_name, sub_path = resolved

        auth = await self._resolve_auth_context(request)
        if isinstance(auth, Response):
            return auth
        if auth is None:
            # For non-public premium endpoints, return 401 immediately so the
            # global rate limiter cannot mask the auth requirement with 429.
            module = self._registry.get(module_name)
            if (
                module
                and module.manifest.tier == ModuleTier.PREMIUM
                and not self._is_public_subpath(sub_path, module.manifest.public_endpoints)
            ):
                return self._json_response(401, {"detail": "Authentication required"})
            return await call_next(request)
        role, user_id = auth

        module = self._registry.get(module_name)
        if (
            module
            and module.manifest.tier == ModuleTier.PREMIUM
            and role == "user"
            and not self._is_public_subpath(sub_path, module.manifest.public_endpoints)
        ):
            return self._json_response(403, {"detail": "Premium subscription required"})

        quota_response = await self._enforce_quota(user_id, module_name, role)
        if quota_response is not None:
            return quota_response

        return await call_next(request)

    async def _resolve_auth_context(self, request: Request) -> tuple[str, str] | Response | None:
        """Resolve (role, user_id) from JWT or API key.

        Returns tuple for success, None to skip enforcement, Response for errors.
        """
        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            api_key = request.headers.get("x-api-key")
            if not api_key or not self._api_key_resolver:
                return None
            return await self._api_key_resolver(api_key)

        token = auth_header[7:]
        try:
            payload = decode_token(token, self._secret_key)
        except PyJWTError:
            return None
        except Exception as exc:
            logger.exception(
                "Unexpected error decoding token in TierEnforcement: %s",
                exc,
            )
            return self._json_response(500, {"detail": "Internal server error"})

        role = payload.get("role", "user")
        user_id = payload.get("user_id") or payload.get("sub", "")
        return (role, user_id)

    async def _enforce_quota(self, user_id: str, module_name: str, role: str) -> Response | None:
        """Check and increment quota. Returns 429 Response if exceeded, None otherwise."""
        if not self._usage_tracker:
            return None
        if role == "admin":
            await self._usage_tracker.increment(user_id, module_name)
            return None
        allowed = await self._usage_tracker.check_and_increment(user_id, module_name, role)
        if not allowed:
            return self._json_response(429, {"detail": "Quota exceeded"})
        return None

    @staticmethod
    def _is_public_subpath(sub_path: str, public_endpoints: frozenset[str]) -> bool:
        """Check if a sub-path matches any declared public endpoint prefix."""
        return any(
            sub_path == prefix or sub_path.startswith(prefix + "/") for prefix in public_endpoints
        )

    @staticmethod
    def _json_response(status_code: int, body: dict[str, Any]) -> Response:
        cid = correlation_id_var.get()
        if cid is not None:
            body["correlation_id"] = cid
        return Response(
            content=json.dumps(body),
            status_code=status_code,
            media_type="application/json",
        )


async def _resolve_api_key_for_tier(api_key: str) -> tuple[str, str] | None:
    """Resolve an API key to (role, user_id) for tier enforcement.

    Uses the lazy engine singleton from deps -- available after app startup.
    Returns None if the key is invalid, expired, or DB is unreachable.
    """
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from backend.core.api_key_repository import ApiKeyRepository
    from backend.core.deps import _get_engine
    from backend.core.security import hash_api_key

    key_hash = hash_api_key(api_key)
    try:
        engine = _get_engine()
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as session:
            repo = ApiKeyRepository(session)
            user = await repo.resolve_user_by_key_hash(key_hash)
            if not user:
                return None
            return (user.role, str(user.id))
    except (SQLAlchemyError, OSError):
        logger.warning(
            "API key resolution failed in TierEnforcement key_hash_prefix=%s",
            key_hash[:8],
            exc_info=True,
        )
        return None
