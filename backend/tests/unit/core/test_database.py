"""Tests for backend.core.database -- TDD: written before implementation."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from backend.core.database import Base, async_session_factory, create_async_engine_from_url


class TestEngineCreation:
    """Async engine creation from URL."""

    def test_create_engine_returns_async_engine(self) -> None:
        engine = create_async_engine_from_url("sqlite+aiosqlite:///:memory:")
        assert isinstance(engine, AsyncEngine)

    def test_create_engine_with_pool_settings(self) -> None:
        engine = create_async_engine_from_url(
            "sqlite+aiosqlite:///:memory:",
            pool_size=5,
            max_overflow=10,
        )
        assert isinstance(engine, AsyncEngine)


class TestSessionFactory:
    """Async session factory produces working sessions."""

    @pytest.fixture
    def engine(self) -> AsyncEngine:
        return create_async_engine_from_url("sqlite+aiosqlite:///:memory:")

    async def test_session_factory_yields_session(self, engine: AsyncEngine) -> None:
        session_gen = async_session_factory(engine)
        session = await anext(session_gen)
        assert isinstance(session, AsyncSession)
        # Clean up
        with pytest.raises(StopAsyncIteration):
            await anext(session_gen)

    async def test_session_can_execute_query(self, engine: AsyncEngine) -> None:
        async with engine.begin() as conn:
            await conn.execute(text("CREATE TABLE test_table (id INTEGER PRIMARY KEY)"))

        session_gen = async_session_factory(engine)
        session = await anext(session_gen)
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1
        with pytest.raises(StopAsyncIteration):
            await anext(session_gen)


class TestBaseModel:
    """SQLAlchemy declarative Base is properly configured."""

    def test_base_has_metadata(self) -> None:
        assert Base.metadata is not None

    def test_can_define_model(self) -> None:
        """Verify a model can be defined using Base."""
        # This tests that Base is a proper declarative base
        assert hasattr(Base, "registry")
