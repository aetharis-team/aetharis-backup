"""Tests for RGPD fields on User model and schemas (6c.1)."""

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.core.database import Base
from backend.core.models import User
from backend.core.schemas import RegisterRequest, UserResponse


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


class TestUserRGPDFields:
    """User model RGPD field defaults and types."""

    async def test_consented_at_stored(self, session: AsyncSession) -> None:
        now = datetime.now(UTC)
        user = User(
            email="consent@example.com",
            hashed_password="hash",
            consented_at=now,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert user.consented_at is not None

    async def test_newsletter_opt_in_default_false(self, session: AsyncSession) -> None:
        user = User(
            email="news@example.com",
            hashed_password="hash",
            consented_at=datetime.now(UTC),
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert user.newsletter_opt_in is False

    async def test_newsletter_opt_in_set_true(self, session: AsyncSession) -> None:
        user = User(
            email="newstrue@example.com",
            hashed_password="hash",
            consented_at=datetime.now(UTC),
            newsletter_opt_in=True,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert user.newsletter_opt_in is True

    async def test_deletion_requested_at_default_none(self, session: AsyncSession) -> None:
        user = User(
            email="del@example.com",
            hashed_password="hash",
            consented_at=datetime.now(UTC),
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert user.deletion_requested_at is None

    async def test_deletion_requested_at_set(self, session: AsyncSession) -> None:
        now = datetime.now(UTC)
        user = User(
            email="delset@example.com",
            hashed_password="hash",
            consented_at=now,
            deletion_requested_at=now,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert user.deletion_requested_at is not None

    async def test_consented_at_type_datetime(self, session: AsyncSession) -> None:
        user = User(
            email="type@example.com",
            hashed_password="hash",
            consented_at=datetime.now(UTC),
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert isinstance(user.consented_at, datetime)


class TestRegisterRequestRGPD:
    """RegisterRequest consent validation."""

    def test_consent_true_accepted(self) -> None:
        req = RegisterRequest(
            email="ok@example.com",
            password="securepass123",
            consent=True,
        )
        assert req.consent is True

    def test_consent_false_rejected(self) -> None:
        with pytest.raises(ValidationError, match="consent"):
            RegisterRequest(
                email="no@example.com",
                password="securepass123",
                consent=False,
            )

    def test_consent_missing_rejected(self) -> None:
        with pytest.raises(ValidationError):
            RegisterRequest(
                email="miss@example.com",
                password="securepass123",
            )

    def test_newsletter_opt_in_default_false(self) -> None:
        req = RegisterRequest(
            email="ok@example.com",
            password="securepass123",
            consent=True,
        )
        assert req.newsletter_opt_in is False

    def test_newsletter_opt_in_true(self) -> None:
        req = RegisterRequest(
            email="ok@example.com",
            password="securepass123",
            consent=True,
            newsletter_opt_in=True,
        )
        assert req.newsletter_opt_in is True


class TestUserResponseRGPD:
    """UserResponse includes RGPD fields."""

    def test_user_response_has_consented_at(self) -> None:
        resp = UserResponse(
            id=uuid.uuid4(),
            email="u@example.com",
            role="user",
            is_active=True,
            created_at=datetime.now(),
            consented_at=datetime.now(),
            newsletter_opt_in=False,
            deletion_requested_at=None,
        )
        assert resp.consented_at is not None
        assert resp.newsletter_opt_in is False
        assert resp.deletion_requested_at is None


class TestRegressionIssue17:
    """Anti-regression tests for ISSUE-17-A/B/C."""

    async def test_regression_ISSUE17A_consented_at_nullable_in_db(
        self, session: AsyncSession
    ) -> None:
        """ISSUE-17-A: User without consented_at must be storable (pre-007 migration users)."""
        user = User(email="nocon@example.com", hashed_password="hash")
        session.add(user)
        await session.commit()
        await session.refresh(user)
        assert user.consented_at is None

    async def test_regression_ISSUE17A_consented_at_orm_type_is_optional(self) -> None:
        """ISSUE-17-A: ORM column type must be Optional[datetime], not datetime."""
        col = User.__table__.c["consented_at"]
        assert col.nullable is True

    async def test_regression_ISSUE17B_role_has_server_default(self) -> None:
        """ISSUE-17-B: role column must declare server_default matching migration 000."""
        col = User.__table__.c["role"]
        assert col.server_default is not None

    async def test_regression_ISSUE17C_is_active_has_server_default(self) -> None:
        """ISSUE-17-C: is_active column must declare server_default matching migration 000."""
        col = User.__table__.c["is_active"]
        assert col.server_default is not None
