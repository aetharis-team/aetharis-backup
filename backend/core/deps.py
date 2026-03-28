"""FastAPI dependencies for auth, DB sessions, cache, and role checking."""

import asyncio
from collections.abc import AsyncGenerator, Callable

from fastapi import Depends, Header
from jwt.exceptions import PyJWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.config import get_settings
from backend.core.exceptions import AuthenticationError, ForbiddenError
from backend.core.models import User, UserRole
from backend.core.security import decode_token, hash_api_key
from backend.shared.cache import RedisCache

_SUPPORTED_LANGS = ("fr", "en")


def get_language(accept_language: str | None = Header(None, alias="Accept-Language")) -> str:
    """Extract the user's preferred language from the Accept-Language header.

    Returns ``"fr"`` when the header starts with ``"fr"``, otherwise falls back
    to ``"en"``.  Only the two languages supported by the LLM prompts are
    recognised.
    """
    if accept_language:
        tag = accept_language.strip().lower()[:2]
        if tag in _SUPPORTED_LANGS:
            return tag
    return "en"


async def get_db(
    engine: AsyncEngine = Depends(lambda: _get_engine()),
) -> AsyncGenerator[AsyncSession, None]:
    """Yield an async DB session."""
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as session:
        yield session


_engine_instance: AsyncEngine | None = None


def _get_engine() -> AsyncEngine:
    """Lazy engine singleton -- overridden in tests."""
    global _engine_instance
    if _engine_instance is None:
        from backend.core.database import create_async_engine_from_url

        settings = get_settings()
        _engine_instance = create_async_engine_from_url(
            settings.database_url,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            echo=settings.debug,
        )
    return _engine_instance


_cache_instance: RedisCache | None = None
_cache_lock = asyncio.Lock()


async def get_cache() -> RedisCache:
    """Return the shared RedisCache instance.

    Lazily creates a Redis connection on first call.
    Override via ``app.dependency_overrides[get_cache]`` in tests.
    """
    global _cache_instance
    if _cache_instance is not None:
        return _cache_instance
    async with _cache_lock:
        if _cache_instance is None:
            import redis.asyncio as aioredis

            settings = get_settings()
            r = aioredis.from_url(settings.redis_url)
            _cache_instance = RedisCache(redis=r)
    return _cache_instance


async def get_current_user(
    *,
    token: str | None = Header(None, alias="Authorization"),
    api_key: str | None = Header(None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
    secret_key: str | None = None,
) -> User:
    """Resolve the current user from JWT bearer token or API key."""
    settings = get_settings()
    _secret = secret_key or settings.secret_key

    # Try API key first
    if api_key:
        return await _resolve_api_key(api_key, db)

    # Then JWT
    if not token:
        raise AuthenticationError("Not authenticated")

    # Strip "Bearer " prefix if present
    if token.startswith("Bearer "):
        token = token[7:]

    try:
        payload = decode_token(token, _secret)
    except PyJWTError:
        raise AuthenticationError("Invalid token") from None

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid token type")

    # GH-420: check access token JTI blacklist (backward compat: skip if no JTI)
    jti = payload.get("jti")
    if jti:
        from backend.api.v1.auth_repository import TokenRepository

        token_repo = TokenRepository(cache)
        if await token_repo.is_jti_blacklisted(str(jti)):
            raise AuthenticationError("Token revoked")

    email: str | None = payload.get("sub")
    if not email:
        raise AuthenticationError("Invalid token")

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise AuthenticationError("User not found")
    if not user.is_active:
        raise ForbiddenError("Inactive user")

    return user


async def _resolve_api_key(key: str, db: AsyncSession) -> User:
    """Look up a user by API key (O(1) via key_hash unique index)."""
    from backend.core.api_key_repository import ApiKeyRepository

    key_hash = hash_api_key(key)
    repo = ApiKeyRepository(db)
    user = await repo.resolve_user_by_key_hash(key_hash)
    if not user:
        raise AuthenticationError("Invalid API key")
    return user


async def get_current_user_allow_inactive(
    *,
    token: str | None = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
    secret_key: str | None = None,
) -> User:
    """Like get_current_user but allows inactive users (for cancel-deletion)."""
    settings = get_settings()
    _secret = secret_key or settings.secret_key

    if not token:
        raise AuthenticationError("Not authenticated")
    if token.startswith("Bearer "):
        token = token[7:]

    try:
        payload = decode_token(token, _secret)
    except PyJWTError:
        raise AuthenticationError("Invalid token") from None

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid token type")

    email: str | None = payload.get("sub")
    if not email:
        raise AuthenticationError("Invalid token")

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise AuthenticationError("User not found")

    return user


def require_role(*roles: UserRole) -> Callable:
    """Factory that returns a dependency checking the user's role."""

    def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in [r.value if isinstance(r, UserRole) else r for r in roles]:
            raise ForbiddenError("Insufficient permissions")
        return current_user

    return checker
