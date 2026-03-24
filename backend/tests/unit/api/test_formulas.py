"""Tests for the formulas API router."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fakeredis.aioredis import FakeRedis
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.config import get_settings
from backend.core.models import User, UserRole
from backend.core.security import create_access_token
from backend.shared.formula_repository import FormulaRepository
from backend.tests.conftest import HASHED_TEST_PASSWORD

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from fastapi import FastAPI

    from backend.shared.formula_models import Formula

    pass


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def formulas_app(
    test_engine: AsyncEngine, fake_redis: FakeRedis, _truncate_tables: None
) -> FastAPI:
    """App with formulas router + auth."""
    from backend.core.deps import get_cache, get_db
    from backend.main import create_app
    from backend.shared.cache import RedisCache

    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        maker = async_sessionmaker(test_engine, expire_on_commit=False)
        async with maker() as session:
            yield session

    test_cache = RedisCache(redis=fake_redis, prefix="aetharis")

    async def override_get_cache() -> RedisCache:
        return test_cache

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache
    return app


@pytest.fixture
async def formulas_client(formulas_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=formulas_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def admin_user(test_session: AsyncSession) -> User:
    user = User(
        email="admin@test.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.ADMIN,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def admin_headers(admin_user: User) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(admin_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def regular_user(test_session: AsyncSession) -> User:
    user = User(
        email="user@test.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.USER,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def user_headers(regular_user: User) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(regular_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def seeded_formula(test_session: AsyncSession) -> Formula:
    repo = FormulaRepository(test_session)
    f = await repo.create_formula(
        key="test.api_formula",
        name="API Test Formula",
        expression="x + y",
        parameters={"x": {"default": 1}, "y": {"default": 2}},
        category="testing",
        is_system=False,
    )
    await test_session.commit()
    return f


# ---------------------------------------------------------------------------
# TestListFormulas
# ---------------------------------------------------------------------------


class TestListFormulas:
    """GET /api/v1/formulas"""

    async def test_list_returns_formulas(
        self, formulas_client: AsyncClient, user_headers: dict, seeded_formula: Formula
    ) -> None:
        resp = await formulas_client.get("/api/v1/formulas", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        assert len(data["formulas"]) >= 1

    async def test_filter_module(
        self, formulas_client: AsyncClient, user_headers: dict, seeded_formula: Formula
    ) -> None:
        resp = await formulas_client.get(
            "/api/v1/formulas", params={"module": "test"}, headers=user_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert all(f["module"] == "test" for f in data["formulas"])

    async def test_filter_category(
        self, formulas_client: AsyncClient, user_headers: dict, seeded_formula: Formula
    ) -> None:
        resp = await formulas_client.get(
            "/api/v1/formulas", params={"category": "testing"}, headers=user_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert all(f["category"] == "testing" for f in data["formulas"])

    async def test_pagination(
        self, formulas_client: AsyncClient, user_headers: dict, seeded_formula: Formula
    ) -> None:
        resp = await formulas_client.get(
            "/api/v1/formulas", params={"offset": 0, "limit": 1}, headers=user_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["limit"] == 1

    async def test_401_without_auth(self, formulas_client: AsyncClient) -> None:
        resp = await formulas_client.get("/api/v1/formulas")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# TestGetFormula
# ---------------------------------------------------------------------------


class TestGetFormula:
    """GET /api/v1/formulas/{key}"""

    async def test_get_existing(
        self, formulas_client: AsyncClient, user_headers: dict, seeded_formula: Formula
    ) -> None:
        resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula", headers=user_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["key"] == "test.api_formula"
        assert data["expression"] == "x + y"

    async def test_404_unknown_key(self, formulas_client: AsyncClient, user_headers: dict) -> None:
        resp = await formulas_client.get(
            "/api/v1/formulas/by-key/nonexistent.key", headers=user_headers
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# TestUpdateFormula
# ---------------------------------------------------------------------------


class TestUpdateFormula:
    """PUT /api/v1/formulas/{key}"""

    async def test_admin_can_update(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.patch(
            "/api/v1/formulas/by-key/test.api_formula",
            json={"name": "Renamed Formula", "change_summary": "Renamed"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Renamed Formula"
        assert data["version"] == 2

    async def test_non_admin_403(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.patch(
            "/api/v1/formulas/by-key/test.api_formula",
            json={"name": "Hacked"},
            headers=user_headers,
        )
        assert resp.status_code == 403

    async def test_invalid_expression_422(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.patch(
            "/api/v1/formulas/by-key/test.api_formula",
            json={"expression": "import os"},
            headers=admin_headers,
        )
        assert resp.status_code == 422

    async def test_update_creates_version(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        await formulas_client.patch(
            "/api/v1/formulas/by-key/test.api_formula",
            json={"name": "Version Test"},
            headers=admin_headers,
        )
        resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula/versions",
            headers=admin_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["versions"]) == 1
        assert data["versions"][0]["expression"] == "x + y"  # old value snapshot


# ---------------------------------------------------------------------------
# TestPreviewFormula
# ---------------------------------------------------------------------------


class TestPreviewFormula:
    """POST /api/v1/formulas/{key}/preview"""

    async def test_preview_with_defaults(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/preview",
            json={"variables": {"x": 3, "y": 4}},
            headers=user_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["result"] == 7

    async def test_preview_expression_override(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/preview",
            json={"variables": {"x": 3, "y": 4}, "expression_override": "x * y"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["result"] == 12

    async def test_preview_expression_override_non_admin_403(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/preview",
            json={"variables": {"x": 3, "y": 4}, "expression_override": "x * y"},
            headers=user_headers,
        )
        assert resp.status_code == 403

    async def test_preview_invalid_expression_422(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/preview",
            json={"variables": {"x": 1}, "expression_override": "for i in range(10): pass"},
            headers=admin_headers,
        )
        assert resp.status_code == 422

    async def test_regression_F173_preview_large_exponent_422(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        """F-173: preview endpoint rejects DoS expressions with large exponents."""
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/preview",
            json={"variables": {"x": 1}, "expression_override": "2**9999999"},
            headers=admin_headers,
        )
        assert resp.status_code == 422

    async def test_regression_F174_preview_rejects_string_variables(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        """F-174: preview endpoint rejects non-numeric variable values."""
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/preview",
            json={"variables": {"x": "malicious_string", "y": 2}},
            headers=user_headers,
        )
        assert resp.status_code == 422

    async def test_regression_F174_preview_rejects_list_variables(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        """F-174: preview endpoint rejects list values in variables."""
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/preview",
            json={"variables": {"x": [1, 2, 3], "y": 2}},
            headers=user_headers,
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# TestListVersions
# ---------------------------------------------------------------------------


class TestListVersions:
    """GET /api/v1/formulas/{key}/versions"""

    async def test_empty_versions(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula/versions",
            headers=user_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["versions"] == []
        assert data["current_version"] == 1

    async def test_versions_after_update(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        await formulas_client.patch(
            "/api/v1/formulas/by-key/test.api_formula",
            json={"name": "Updated"},
            headers=admin_headers,
        )
        resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula/versions",
            headers=admin_headers,
        )
        data = resp.json()
        assert data["current_version"] == 2
        assert len(data["versions"]) == 1


# ---------------------------------------------------------------------------
# TestRevertFormula
# ---------------------------------------------------------------------------


class TestRevertFormula:
    """POST /api/v1/formulas/{key}/revert"""

    async def test_admin_revert(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        # Update first
        await formulas_client.patch(
            "/api/v1/formulas/by-key/test.api_formula",
            json={"name": "Changed"},
            headers=admin_headers,
        )
        # Revert
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/revert",
            json={"target_version": 1},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["expression"] == "x + y"
        assert data["version"] == 3

    async def test_non_admin_403(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/revert",
            json={"target_version": 1},
            headers=user_headers,
        )
        assert resp.status_code == 403

    async def test_invalid_version_404(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/revert",
            json={"target_version": 999},
            headers=admin_headers,
        )
        assert resp.status_code == 404

    async def test_regression_F175_revert_error_uses_static_message(
        self,
        formulas_client: AsyncClient,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        """Revert with invalid version must return a static error message,
        not leak internal exception details (F-175)."""
        resp = await formulas_client.post(
            "/api/v1/formulas/by-key/test.api_formula/revert",
            json={"target_version": 999},
            headers=admin_headers,
        )
        assert resp.status_code == 404
        detail = resp.json()["detail"]
        assert detail == "Target version not found"
        assert "999" not in detail


# ---------------------------------------------------------------------------
# TestUserOverrides
# ---------------------------------------------------------------------------


class TestUserOverrides:
    """User formula override endpoints."""

    async def test_list_overrides_empty(
        self, formulas_client: AsyncClient, user_headers: dict
    ) -> None:
        resp = await formulas_client.get("/api/v1/formulas/my-overrides", headers=user_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_upsert_override(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        resp = await formulas_client.put(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            json={"parameters": {"x": 99}},
            headers=user_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["formula_key"] == "test.api_formula"
        assert data["parameters"] == {"x": 99}

    async def test_get_override(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        # Create first
        await formulas_client.put(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            json={"parameters": {"x": 42}},
            headers=user_headers,
        )
        # Get
        resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            headers=user_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["parameters"] == {"x": 42}

    async def test_get_override_404(self, formulas_client: AsyncClient, user_headers: dict) -> None:
        resp = await formulas_client.get(
            "/api/v1/formulas/by-key/nonexistent/my-override",
            headers=user_headers,
        )
        assert resp.status_code == 404

    async def test_update_existing_override(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        # Create
        await formulas_client.put(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            json={"parameters": {"x": 1}},
            headers=user_headers,
        )
        # Update
        resp = await formulas_client.put(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            json={"parameters": {"x": 999}},
            headers=user_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["parameters"] == {"x": 999}

        # Only one override should exist
        list_resp = await formulas_client.get("/api/v1/formulas/my-overrides", headers=user_headers)
        assert len(list_resp.json()) == 1

    async def test_delete_override(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        # Create
        await formulas_client.put(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            json={"parameters": {"x": 1}},
            headers=user_headers,
        )
        # Delete
        resp = await formulas_client.delete(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            headers=user_headers,
        )
        assert resp.status_code == 204

        # Verify gone
        get_resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            headers=user_headers,
        )
        assert get_resp.status_code == 404

    async def test_delete_nonexistent_404(
        self, formulas_client: AsyncClient, user_headers: dict
    ) -> None:
        resp = await formulas_client.delete(
            "/api/v1/formulas/by-key/nonexistent/my-override",
            headers=user_headers,
        )
        assert resp.status_code == 404

    async def test_401_without_auth(self, formulas_client: AsyncClient) -> None:
        resp = await formulas_client.get("/api/v1/formulas/my-overrides")
        assert resp.status_code == 401

    async def test_upsert_nonexistent_formula_404(
        self, formulas_client: AsyncClient, user_headers: dict
    ) -> None:
        resp = await formulas_client.put(
            "/api/v1/formulas/by-key/nonexistent.key/my-override",
            json={"parameters": {"x": 1}},
            headers=user_headers,
        )
        assert resp.status_code == 404

    async def test_overrides_isolated_per_user(
        self,
        formulas_client: AsyncClient,
        user_headers: dict,
        admin_headers: dict,
        seeded_formula: Formula,
    ) -> None:
        # User creates override
        await formulas_client.put(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            json={"parameters": {"x": 100}},
            headers=user_headers,
        )
        # Admin creates override for same formula
        await formulas_client.put(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            json={"parameters": {"x": 200}},
            headers=admin_headers,
        )

        # Each sees their own
        user_resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            headers=user_headers,
        )
        admin_resp = await formulas_client.get(
            "/api/v1/formulas/by-key/test.api_formula/my-override",
            headers=admin_headers,
        )
        assert user_resp.json()["parameters"] == {"x": 100}
        assert admin_resp.json()["parameters"] == {"x": 200}
