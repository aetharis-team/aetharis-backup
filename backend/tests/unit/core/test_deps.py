"""Tests for backend.core.deps -- TDD: written before implementation."""

import contextlib
from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from backend.core.deps import get_current_user, get_db, get_language, require_role
from backend.core.exceptions import AuthenticationError, ForbiddenError
from backend.core.models import ApiKey, User, UserRole
from backend.core.security import (
    create_access_token,
    generate_api_key,
    hash_api_key,
)
from backend.shared.cache import RedisCache
from backend.tests.conftest import HASHED_TEST_PASSWORD

SECRET = "test-secret-key-for-unit-tests-ok"


class TestGetDb:
    """get_db yields an async session."""

    async def test_get_db_yields_session(self, test_engine: AsyncEngine) -> None:
        from sqlalchemy.ext.asyncio import AsyncSession as _AsyncSession

        gen = get_db(engine=test_engine)
        session = await gen.__anext__()
        assert isinstance(session, _AsyncSession)
        # cleanup
        with contextlib.suppress(StopAsyncIteration):
            await gen.__anext__()


class TestGetCurrentUser:
    """get_current_user resolves JWT or API key to a User."""

    async def test_get_current_user_valid_jwt(
        self, test_session: AsyncSession, test_user: User, cache: RedisCache
    ) -> None:
        token = create_access_token(test_user.email, SECRET)
        user = await get_current_user(
            token=token, api_key=None, db=test_session, cache=cache, secret_key=SECRET
        )
        assert user.email == test_user.email

    async def test_get_current_user_expired_jwt(
        self, test_session: AsyncSession, test_user: User, cache: RedisCache
    ) -> None:
        token = create_access_token(test_user.email, SECRET, expires_delta=timedelta(seconds=-1))
        with pytest.raises(AuthenticationError) as exc_info:
            await get_current_user(
                token=token, api_key=None, db=test_session, cache=cache, secret_key=SECRET
            )
        assert exc_info.value.status_code == 401

    async def test_get_current_user_invalid_jwt(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        with pytest.raises(AuthenticationError) as exc_info:
            await get_current_user(
                token="invalid.token.here",
                api_key=None,
                db=test_session,
                cache=cache,
                secret_key=SECRET,
            )
        assert exc_info.value.status_code == 401

    async def test_get_current_user_missing_token(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        with pytest.raises(AuthenticationError) as exc_info:
            await get_current_user(
                token=None, api_key=None, db=test_session, cache=cache, secret_key=SECRET
            )
        assert exc_info.value.status_code == 401

    async def test_get_current_user_inactive_user(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        user = User(
            email="inactive@example.com",
            hashed_password=HASHED_TEST_PASSWORD,
            is_active=False,
        )
        test_session.add(user)
        await test_session.commit()
        token = create_access_token("inactive@example.com", SECRET)
        with pytest.raises(ForbiddenError) as exc_info:
            await get_current_user(
                token=token, api_key=None, db=test_session, cache=cache, secret_key=SECRET
            )
        assert exc_info.value.status_code == 403

    async def test_get_current_user_api_key(self, test_session: AsyncSession) -> None:
        user = User(
            email="apiuser@example.com",
            hashed_password=HASHED_TEST_PASSWORD,
        )
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)
        key = generate_api_key()
        api_key_obj = ApiKey(user_id=user.id, key_hash=hash_api_key(key), name="test")
        test_session.add(api_key_obj)
        await test_session.commit()
        result = await get_current_user(token=None, api_key=key, db=test_session, secret_key=SECRET)
        assert result.email == "apiuser@example.com"


class TestRequireRole:
    """require_role factory returns a dependency that checks roles."""

    def test_require_role_allowed(self) -> None:
        checker = require_role(UserRole.ADMIN)
        admin = User(
            email="admin@example.com",
            hashed_password="hash",
            role=UserRole.ADMIN,
        )
        result = checker(admin)
        assert result.email == "admin@example.com"

    def test_require_role_forbidden(self) -> None:
        checker = require_role(UserRole.ADMIN)
        user = User(
            email="user@example.com",
            hashed_password="hash",
            role=UserRole.USER,
        )
        with pytest.raises(ForbiddenError) as exc_info:
            checker(user)
        assert exc_info.value.status_code == 403


class TestGetLanguage:
    """get_language extracts a supported language from the Accept-Language header."""

    def test_fr_header(self) -> None:
        assert get_language("fr") == "fr"

    def test_fr_fr_header(self) -> None:
        assert get_language("fr-FR") == "fr"

    def test_en_header(self) -> None:
        assert get_language("en") == "en"

    def test_en_us_header(self) -> None:
        assert get_language("en-US") == "en"

    def test_none_falls_back_to_en(self) -> None:
        assert get_language(None) == "en"

    def test_empty_string_falls_back_to_en(self) -> None:
        assert get_language("") == "en"

    def test_unsupported_lang_falls_back_to_en(self) -> None:
        assert get_language("de") == "en"

    def test_whitespace_only_falls_back_to_en(self) -> None:
        assert get_language("   ") == "en"

    def test_case_insensitive_fr(self) -> None:
        assert get_language("FR") == "fr"

    def test_case_insensitive_en(self) -> None:
        assert get_language("EN") == "en"
