"""Tests for backend.core.models -- TDD: written before implementation."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.core.database import Base
from backend.core.models import ApiKey, User, UserRole


@pytest.fixture
async def engine():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session(engine):
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as sess:
        yield sess


class TestUserRole:
    """UserRole enum values."""

    def test_user_role_enum_values(self) -> None:
        assert UserRole.USER == "user"
        assert UserRole.PREMIUM == "premium"
        assert UserRole.ADMIN == "admin"


class TestUserModel:
    """User ORM model CRUD."""

    async def test_user_model_create(self, session: AsyncSession) -> None:
        user = User(
            email="test@example.com",
            hashed_password="$2b$12$fakehash",
        )
        session.add(user)
        await session.commit()
        result = await session.execute(select(User).where(User.email == "test@example.com"))
        fetched = result.scalar_one()
        assert fetched.email == "test@example.com"
        assert isinstance(fetched.id, uuid.UUID)

    async def test_user_model_email_unique(self, session: AsyncSession) -> None:
        user1 = User(email="dup@example.com", hashed_password="hash1")
        user2 = User(email="dup@example.com", hashed_password="hash2")
        session.add(user1)
        await session.commit()
        session.add(user2)
        with pytest.raises(IntegrityError):
            await session.commit()

    async def test_user_model_defaults(self, session: AsyncSession) -> None:
        user = User(email="defaults@example.com", hashed_password="hash")
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert user.role == UserRole.USER
        assert user.is_active is True
        assert user.created_at is not None


class TestApiKeyModel:
    """ApiKey ORM model CRUD."""

    async def test_api_key_model_create(self, session: AsyncSession) -> None:
        user = User(email="keyuser@example.com", hashed_password="hash")
        session.add(user)
        await session.commit()
        await session.refresh(user)
        api_key = ApiKey(
            user_id=user.id,
            key_hash="abc123hash",
            name="test-key",
        )
        session.add(api_key)
        await session.commit()
        result = await session.execute(select(ApiKey).where(ApiKey.name == "test-key"))
        fetched = result.scalar_one()
        assert fetched.key_hash == "abc123hash"

    async def test_api_key_model_foreign_key(self, session: AsyncSession) -> None:
        user = User(email="fktest@example.com", hashed_password="hash")
        session.add(user)
        await session.commit()
        await session.refresh(user)
        api_key = ApiKey(user_id=user.id, key_hash="fkhash", name="fk-key")
        session.add(api_key)
        await session.commit()
        await session.refresh(api_key)
        assert api_key.user_id == user.id
