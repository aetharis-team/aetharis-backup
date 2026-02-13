"""Tests for UserSettings model -- TDD: written before implementation."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import User, UserSettings


class TestUserSettingsModel:
    """UserSettings ORM model."""

    async def test_create_user_settings(
        self, test_session: AsyncSession, test_user: User
    ) -> None:
        settings = UserSettings(user_id=test_user.id)
        test_session.add(settings)
        await test_session.commit()
        result = await test_session.execute(
            select(UserSettings).where(UserSettings.user_id == test_user.id)
        )
        fetched = result.scalar_one()
        assert fetched.user_id == test_user.id

    async def test_default_enabled_modules(
        self, test_session: AsyncSession, test_user: User
    ) -> None:
        settings = UserSettings(user_id=test_user.id)
        test_session.add(settings)
        await test_session.commit()
        await test_session.refresh(settings)
        assert isinstance(settings.enabled_modules, list)
        assert "cosmic_queries" in settings.enabled_modules
        assert "discovery_engine" in settings.enabled_modules

    async def test_custom_enabled_modules(
        self, test_session: AsyncSession, test_user: User
    ) -> None:
        settings = UserSettings(
            user_id=test_user.id,
            enabled_modules=["cosmic_queries", "launch_risk"],
        )
        test_session.add(settings)
        await test_session.commit()
        await test_session.refresh(settings)
        assert settings.enabled_modules == ["cosmic_queries", "launch_risk"]

    async def test_user_settings_unique_per_user(
        self, test_session: AsyncSession, test_user: User
    ) -> None:
        s1 = UserSettings(user_id=test_user.id)
        test_session.add(s1)
        await test_session.commit()
        s2 = UserSettings(user_id=test_user.id)
        test_session.add(s2)
        with pytest.raises(IntegrityError):
            await test_session.commit()

    async def test_toggle_module_on(
        self, test_session: AsyncSession, test_user: User
    ) -> None:
        settings = UserSettings(
            user_id=test_user.id,
            enabled_modules=["cosmic_queries"],
        )
        test_session.add(settings)
        await test_session.commit()
        settings.enabled_modules = [*settings.enabled_modules, "launch_risk"]
        await test_session.commit()
        await test_session.refresh(settings)
        assert "launch_risk" in settings.enabled_modules

    async def test_toggle_module_off(
        self, test_session: AsyncSession, test_user: User
    ) -> None:
        settings = UserSettings(
            user_id=test_user.id,
            enabled_modules=["cosmic_queries", "discovery_engine"],
        )
        test_session.add(settings)
        await test_session.commit()
        settings.enabled_modules = [
            m for m in settings.enabled_modules if m != "discovery_engine"
        ]
        await test_session.commit()
        await test_session.refresh(settings)
        assert "discovery_engine" not in settings.enabled_modules
        assert "cosmic_queries" in settings.enabled_modules
