"""Tests for admin RGPD endpoints and purge scheduler (6c.3)."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.models import User, UserRole
from backend.core.security import create_access_token
from backend.tests.conftest import HASHED_TEST_PASSWORD

SECRET = get_settings().secret_key


@pytest.fixture
async def admin_user(test_session: AsyncSession) -> User:
    user = User(
        email="admin@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.ADMIN,
        consented_at=datetime.now(UTC),
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
async def pending_deletion_user(test_session: AsyncSession) -> User:
    user = User(
        email="pending@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        consented_at=datetime.now(UTC),
        is_active=False,
        deletion_requested_at=datetime.now(UTC) - timedelta(hours=72),
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
async def recent_deletion_user(test_session: AsyncSession) -> User:
    user = User(
        email="recent@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        consented_at=datetime.now(UTC),
        is_active=False,
        deletion_requested_at=datetime.now(UTC) - timedelta(hours=24),
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


# -- Admin endpoints -----------------------------------------------------------


class TestPendingDeletions:
    """GET /api/v1/admin/gdpr/pending-deletions"""

    async def test_pending_deletions_200(
        self,
        test_client: AsyncClient,
        admin_user: User,
        pending_deletion_user: User,
    ) -> None:
        token = create_access_token(admin_user.email, SECRET, role=admin_user.role)
        resp = await test_client.get(
            "/api/v1/admin/gdpr/pending-deletions",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["users"]) >= 1
        emails = [u["email"] for u in data["users"]]
        assert "pending@example.com" in emails

    async def test_pending_deletions_non_admin_403(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.get(
            "/api/v1/admin/gdpr/pending-deletions",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403


class TestAdminForcePurge:
    """POST /api/v1/admin/gdpr/purge/{user_id}"""

    async def test_force_purge_200(
        self,
        test_client: AsyncClient,
        admin_user: User,
        pending_deletion_user: User,
        test_session: AsyncSession,
    ) -> None:
        token = create_access_token(admin_user.email, SECRET, role=admin_user.role)
        uid = pending_deletion_user.id
        resp = await test_client.post(
            f"/api/v1/admin/gdpr/purge/{uid}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert "purged" in resp.json()["message"]

    async def test_force_purge_not_found_404(
        self,
        test_client: AsyncClient,
        admin_user: User,
    ) -> None:
        import uuid

        token = create_access_token(admin_user.email, SECRET, role=admin_user.role)
        resp = await test_client.post(
            f"/api/v1/admin/gdpr/purge/{uuid.uuid4()}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 404

    async def test_force_purge_no_deletion_request_409(
        self,
        test_client: AsyncClient,
        admin_user: User,
        test_session: AsyncSession,
    ) -> None:
        """Purging a user who has no active deletion request returns 409."""
        active_user = User(
            email="active@example.com",
            hashed_password=HASHED_TEST_PASSWORD,
            consented_at=datetime.now(UTC),
            is_active=True,
            deletion_requested_at=None,
        )
        test_session.add(active_user)
        await test_session.commit()
        await test_session.refresh(active_user)

        token = create_access_token(admin_user.email, SECRET, role=admin_user.role)
        resp = await test_client.post(
            f"/api/v1/admin/gdpr/purge/{active_user.id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 409

    async def test_force_purge_non_admin_403(
        self,
        test_client: AsyncClient,
        test_user: User,
        pending_deletion_user: User,
    ) -> None:
        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.post(
            f"/api/v1/admin/gdpr/purge/{pending_deletion_user.id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403


# -- Scheduler tests -----------------------------------------------------------


class TestPurgeSchedulerJob:
    """purge_deleted_users scheduler logic."""

    async def test_purge_job_deletes_expired_users(
        self,
        test_session: AsyncSession,
        pending_deletion_user: User,
    ) -> None:
        """Users with deletion_requested_at > 48h should be purged."""
        from backend.core.scheduler import purge_deleted_users

        # pending_deletion_user has 72h old request
        await purge_deleted_users(test_session)
        deleted = await test_session.get(User, pending_deletion_user.id)
        assert deleted is None

    async def test_purge_job_preserves_recent_users(
        self,
        test_session: AsyncSession,
        recent_deletion_user: User,
    ) -> None:
        """Users with deletion_requested_at < 48h should be preserved."""
        from backend.core.scheduler import purge_deleted_users

        await purge_deleted_users(test_session)
        preserved = await test_session.get(User, recent_deletion_user.id)
        assert preserved is not None
