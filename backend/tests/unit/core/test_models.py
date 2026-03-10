"""Tests for backend.core.models -- TDD: written before implementation."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import ApiKey, User, UserRole


class TestUserRole:
    """UserRole enum values."""

    def test_user_role_enum_values(self) -> None:
        assert UserRole.USER == "user"
        assert UserRole.PREMIUM == "premium"
        assert UserRole.ADMIN == "admin"


class TestUserModel:
    """User ORM model CRUD."""

    async def test_user_model_create(self, test_session: AsyncSession) -> None:
        user = User(
            email="test@example.com",
            hashed_password="$2b$12$fakehash",
        )
        test_session.add(user)
        await test_session.commit()
        result = await test_session.execute(select(User).where(User.email == "test@example.com"))
        fetched = result.scalar_one()
        assert fetched.email == "test@example.com"
        assert isinstance(fetched.id, uuid.UUID)

    async def test_user_model_email_unique(self, test_session: AsyncSession) -> None:
        user1 = User(email="dup@example.com", hashed_password="hash1")
        user2 = User(email="dup@example.com", hashed_password="hash2")
        test_session.add(user1)
        await test_session.commit()
        test_session.add(user2)
        with pytest.raises(IntegrityError):
            await test_session.commit()

    async def test_user_model_defaults(self, test_session: AsyncSession) -> None:
        user = User(email="defaults@example.com", hashed_password="hash")
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)
        assert user.role == UserRole.USER
        assert user.is_active is True
        assert user.created_at is not None


class TestApiKeyModel:
    """ApiKey ORM model CRUD."""

    async def test_api_key_model_create(self, test_session: AsyncSession) -> None:
        user = User(email="keyuser@example.com", hashed_password="hash")
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)
        api_key = ApiKey(
            user_id=user.id,
            key_hash="abc123hash",
            name="test-key",
        )
        test_session.add(api_key)
        await test_session.commit()
        result = await test_session.execute(select(ApiKey).where(ApiKey.name == "test-key"))
        fetched = result.scalar_one()
        assert fetched.key_hash == "abc123hash"

    async def test_api_key_model_foreign_key(self, test_session: AsyncSession) -> None:
        user = User(email="fktest@example.com", hashed_password="hash")
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)
        api_key = ApiKey(user_id=user.id, key_hash="fkhash", name="fk-key")
        test_session.add(api_key)
        await test_session.commit()
        await test_session.refresh(api_key)
        assert api_key.user_id == user.id
