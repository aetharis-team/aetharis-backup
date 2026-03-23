"""Tests for GDPR service and auth RGPD endpoints (6c.2)."""

import uuid
from datetime import UTC, datetime

import pytest
from fakeredis.aioredis import FakeRedis
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.exceptions import DeletionNotRequestedError, NotFoundError
from backend.core.gdpr_service import GDPRService
from backend.core.models import User, UserSettings
from backend.core.security import create_access_token
from backend.modules.cosmic_queries.models import QueryHistory, SavedQuery
from backend.modules.discovery_engine.models import DiscoveryRule
from backend.modules.globe_3d.models import SavedView, TrackedObject
from backend.modules.launch_risk.models import RiskAssessment
from backend.shared.formula_models import UserFormulaOverride
from backend.tests.conftest import HASHED_TEST_PASSWORD

SECRET = get_settings().secret_key


@pytest.fixture
def gdpr() -> GDPRService:
    return GDPRService()


@pytest.fixture
async def user_with_data(test_session: AsyncSession) -> User:
    """Create a user with data across multiple tables."""
    user = User(
        email="gdpr@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        consented_at=datetime.now(UTC),
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)

    # Add data across modules
    test_session.add(UserSettings(user_id=user.id, enabled_modules=["cosmic_queries"]))
    test_session.add(
        QueryHistory(
            user_id=user.id,
            catalog_type="vizier",
            catalog_name="gaia",
            query_params={"ra": 0, "dec": 0},
            result_count=10,
            display_label="Gaia query",
        )
    )
    test_session.add(SavedQuery(user_id=user.id, name="test-saved", query_params={"ra": 1}))
    test_session.add(
        DiscoveryRule(
            user_id=user.id,
            name="test-rule",
            conditions=[{"field": "mag", "operator": ">", "value": 10}],
        )
    )
    test_session.add(
        RiskAssessment(
            user_id=user.id,
            launch_site="cape_canaveral",
            target_orbit="leo_400",
            overall_score=42.0,
            risk_level="moderate",
            success_probability=0.85,
            collision_probability=0.001,
            conjunction_events=3,
            risk_factors={"debris": 10},
            high_risk_objects=[],
            recommendations=[],
            optimal_windows=[],
            density_analysis={},
        )
    )
    test_session.add(SavedView(user_id=user.id, name="default-view", camera_position={}))
    test_session.add(TrackedObject(user_id=user.id, norad_id=25544))
    test_session.add(
        UserFormulaOverride(
            user_id=user.id,
            formula_key="orbital.hohmann_delta_v",
            parameters={"mu": 3.986e14},
        )
    )
    await test_session.commit()
    return user


# -- Service tests -------------------------------------------------------------


class TestGDPRServiceExport:
    """GDPRService.export_user_data"""

    async def test_export_contains_all_tables(
        self, gdpr: GDPRService, user_with_data: User, test_session: AsyncSession
    ) -> None:
        data = await gdpr.export_user_data(user_with_data.id, test_session)
        assert data["profile"]["email"] == "gdpr@example.com"
        assert len(data["settings"]) == 1
        assert len(data["cosmic_queries"]["history"]) == 1
        assert len(data["cosmic_queries"]["saved_queries"]) == 1
        assert len(data["discovery_engine"]["rules"]) == 1
        assert len(data["launch_risk"]["assessments"]) == 1
        assert len(data["globe_3d"]["saved_views"]) == 1
        assert len(data["globe_3d"]["tracked_objects"]) == 1
        assert "exported_at" in data

    async def test_export_empty_user(self, gdpr: GDPRService, test_session: AsyncSession) -> None:
        user = User(
            email="empty@example.com",
            hashed_password="hash",
            consented_at=datetime.now(UTC),
        )
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)
        data = await gdpr.export_user_data(user.id, test_session)
        assert data["profile"]["email"] == "empty@example.com"
        assert data["api_keys"] == []
        assert data["cosmic_queries"]["history"] == []

    async def test_export_no_password_leak(
        self, gdpr: GDPRService, user_with_data: User, test_session: AsyncSession
    ) -> None:
        data = await gdpr.export_user_data(user_with_data.id, test_session)
        assert "hashed_password" not in data["profile"]
        assert "password" not in data["profile"]

    async def test_regression_ISSUE22A_export_includes_formula_overrides(
        self, gdpr: GDPRService, user_with_data: User, test_session: AsyncSession
    ) -> None:
        """ISSUE-22-A: export_user_data must include UserFormulaOverride (GDPR Art.20)."""
        data = await gdpr.export_user_data(user_with_data.id, test_session)
        assert "formula_overrides" in data
        assert len(data["formula_overrides"]) == 1
        override = data["formula_overrides"][0]
        assert override["formula_key"] == "orbital.hohmann_delta_v"
        assert override["parameters"] == {"mu": 3.986e14}

    async def test_export_user_not_found(
        self, gdpr: GDPRService, test_session: AsyncSession
    ) -> None:
        with pytest.raises(NotFoundError, match="User not found"):
            await gdpr.export_user_data(uuid.uuid4(), test_session)


class TestGDPRServiceDeletion:
    """GDPRService deletion lifecycle."""

    async def test_request_deletion(
        self, gdpr: GDPRService, user_with_data: User, test_session: AsyncSession
    ) -> None:
        await gdpr.request_deletion(user_with_data.id, test_session)
        await test_session.refresh(user_with_data)
        assert user_with_data.is_active is False
        assert user_with_data.deletion_requested_at is not None

    async def test_cancel_deletion(
        self, gdpr: GDPRService, user_with_data: User, test_session: AsyncSession
    ) -> None:
        await gdpr.request_deletion(user_with_data.id, test_session)
        await gdpr.cancel_deletion(user_with_data.id, test_session)
        await test_session.refresh(user_with_data)
        assert user_with_data.is_active is True
        assert user_with_data.deletion_requested_at is None

    async def test_purge_removes_user(
        self, gdpr: GDPRService, user_with_data: User, test_session: AsyncSession
    ) -> None:
        uid = user_with_data.id
        await gdpr.request_deletion(uid, test_session)
        await gdpr.purge_user(uid, test_session)
        deleted = await test_session.get(User, uid)
        assert deleted is None

    async def test_purge_rejects_cancelled_deletion(
        self, gdpr: GDPRService, user_with_data: User, test_session: AsyncSession
    ) -> None:
        uid = user_with_data.id
        with pytest.raises(DeletionNotRequestedError):
            await gdpr.purge_user(uid, test_session)

    async def test_purge_cleans_redis(self, gdpr: GDPRService, test_session: AsyncSession) -> None:
        user = User(
            email="redis@example.com",
            hashed_password="hash",
            consented_at=datetime.now(UTC),
        )
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)

        await gdpr.request_deletion(user.id, test_session)

        redis = FakeRedis()
        await redis.set(f"aetharis:usage:{user.id}:cosmic_queries:2026-02-15", "5")
        await redis.set(f"aetharis:usage:{user.id}:launch_risk:2026-02", "10")

        await gdpr.purge_user(user.id, test_session, redis)
        keys = [k async for k in redis.scan_iter(match=f"aetharis:usage:{user.id}:*")]
        assert len(keys) == 0
        await redis.aclose()

    async def test_regression_F169_purge_cleans_email_based_redis_keys(
        self, gdpr: GDPRService, test_session: AsyncSession
    ) -> None:
        """F-169: purge must clean legacy email-based keys, not just UUID-based."""
        user = User(
            email="legacy@example.com",
            hashed_password="hash",
            consented_at=datetime.now(UTC),
        )
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)

        await gdpr.request_deletion(user.id, test_session)

        redis = FakeRedis()
        # UUID-based keys (new format after F-143)
        await redis.set(f"aetharis:usage:{user.id}:cosmic_queries:2026-03-01", "3")
        # Email-based keys (legacy format before F-143)
        await redis.set(f"aetharis:usage:{user.email}:cosmic_queries:2026-02-15", "5")
        await redis.set(f"aetharis:usage:{user.email}:launch_risk:2026-02", "10")

        await gdpr.purge_user(user.id, test_session, redis)
        uuid_keys = [k async for k in redis.scan_iter(match=f"aetharis:usage:{user.id}:*")]
        email_keys = [k async for k in redis.scan_iter(match=f"aetharis:usage:{user.email}:*")]
        assert len(uuid_keys) == 0
        assert len(email_keys) == 0
        await redis.aclose()

    async def test_purge_user_not_found(
        self, gdpr: GDPRService, test_session: AsyncSession
    ) -> None:
        with pytest.raises(NotFoundError, match="User not found"):
            await gdpr.purge_user(uuid.uuid4(), test_session)


# -- API endpoint tests --------------------------------------------------------


class TestExportEndpoint:
    """GET /api/v1/auth/export"""

    async def test_export_200(self, test_client: AsyncClient, test_user: User) -> None:
        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.get(
            "/api/v1/auth/export",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["profile"]["email"] == test_user.email
        assert "exported_at" in data

    async def test_export_unauthenticated_401(self, test_client: AsyncClient) -> None:
        resp = await test_client.get("/api/v1/auth/export")
        assert resp.status_code == 401


class TestDeleteAccountEndpoint:
    """POST /api/v1/auth/delete-account"""

    async def test_delete_account_200(self, test_client: AsyncClient, test_user: User) -> None:
        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.post(
            "/api/v1/auth/delete-account",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["grace_period_hours"] == 48

    async def test_delete_account_unauthenticated_401(self, test_client: AsyncClient) -> None:
        resp = await test_client.post("/api/v1/auth/delete-account")
        assert resp.status_code == 401


class TestCancelDeletionEndpoint:
    """POST /api/v1/auth/cancel-deletion"""

    async def test_cancel_deletion_200(
        self, test_client: AsyncClient, test_user: User, test_session: AsyncSession
    ) -> None:
        test_user.deletion_requested_at = datetime.now(UTC)
        test_user.is_active = False
        test_session.add(test_user)
        await test_session.commit()

        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.post(
            "/api/v1/auth/cancel-deletion",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["is_active"] is True


class TestProfileUpdateEndpoint:
    """PATCH /api/v1/auth/profile"""

    async def test_update_newsletter(self, test_client: AsyncClient, test_user: User) -> None:
        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.patch(
            "/api/v1/auth/profile",
            headers={"Authorization": f"Bearer {token}"},
            json={"newsletter_opt_in": True},
        )
        assert resp.status_code == 200
        assert resp.json()["newsletter_opt_in"] is True

    async def test_profile_unauthenticated_401(self, test_client: AsyncClient) -> None:
        resp = await test_client.patch("/api/v1/auth/profile", json={})
        assert resp.status_code == 401
