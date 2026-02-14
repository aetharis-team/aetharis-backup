"""Tests for Globe 3D ORM models -- CRUD, defaults, constraints."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.modules.globe_3d.models import SavedView, TrackedObject

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User


# -- Helpers ------------------------------------------------------------------


def _camera() -> dict:
    return {"longitude": 2.35, "latitude": 48.86, "height": 10_000_000}


# -- SavedView ----------------------------------------------------------------


class TestSavedViewCRUD:
    """Insert, read, update, delete SavedView."""

    @pytest.mark.anyio
    async def test_insert_and_read(self, test_session: AsyncSession, test_user: User):
        view = SavedView(
            user_id=test_user.id,
            name="Default View",
            camera_position=_camera(),
        )
        test_session.add(view)
        await test_session.commit()
        await test_session.refresh(view)

        assert view.id is not None
        assert isinstance(view.id, uuid.UUID)
        assert view.name == "Default View"
        assert view.camera_position == _camera()

    @pytest.mark.anyio
    async def test_auto_created_at(self, test_session: AsyncSession, test_user: User):
        view = SavedView(
            user_id=test_user.id,
            name="Timestamped",
            camera_position=_camera(),
        )
        test_session.add(view)
        await test_session.commit()
        await test_session.refresh(view)

        assert view.created_at is not None

    @pytest.mark.anyio
    async def test_json_camera_position_roundtrip(
        self, test_session: AsyncSession, test_user: User
    ):
        cam = {"longitude": -73.98, "latitude": 40.74, "height": 5_000_000}
        view = SavedView(
            user_id=test_user.id,
            name="NYC View",
            camera_position=cam,
        )
        test_session.add(view)
        await test_session.commit()

        result = await test_session.execute(
            select(SavedView).where(SavedView.id == view.id)
        )
        loaded = result.scalar_one()
        assert loaded.camera_position == cam

    @pytest.mark.anyio
    async def test_is_default_defaults_false(
        self, test_session: AsyncSession, test_user: User
    ):
        view = SavedView(
            user_id=test_user.id,
            name="No Default",
            camera_position=_camera(),
        )
        test_session.add(view)
        await test_session.commit()
        await test_session.refresh(view)

        assert view.is_default is False

    @pytest.mark.anyio
    async def test_unique_name_per_user(self, test_session: AsyncSession, test_user: User):
        v1 = SavedView(user_id=test_user.id, name="Dup", camera_position=_camera())
        test_session.add(v1)
        await test_session.commit()

        v2 = SavedView(user_id=test_user.id, name="Dup", camera_position=_camera())
        test_session.add(v2)
        with pytest.raises(IntegrityError):
            await test_session.commit()

    @pytest.mark.anyio
    async def test_same_name_different_users(self, test_session: AsyncSession, test_user: User):
        from backend.core.models import User as UserModel
        from backend.core.security import hash_password

        user2 = UserModel(
            email="other@example.com",
            hashed_password=hash_password("pass123"),
        )
        test_session.add(user2)
        await test_session.commit()
        await test_session.refresh(user2)

        v1 = SavedView(user_id=test_user.id, name="Shared", camera_position=_camera())
        v2 = SavedView(user_id=user2.id, name="Shared", camera_position=_camera())
        test_session.add_all([v1, v2])
        await test_session.commit()

        assert v1.id != v2.id

    @pytest.mark.anyio
    async def test_filter_by_user(self, test_session: AsyncSession, test_user: User):
        v1 = SavedView(user_id=test_user.id, name="A", camera_position=_camera())
        v2 = SavedView(user_id=test_user.id, name="B", camera_position=_camera())
        test_session.add_all([v1, v2])
        await test_session.commit()

        result = await test_session.execute(
            select(SavedView).where(SavedView.user_id == test_user.id)
        )
        views = result.scalars().all()
        assert len(views) == 2

    @pytest.mark.anyio
    async def test_update(self, test_session: AsyncSession, test_user: User):
        view = SavedView(user_id=test_user.id, name="Old", camera_position=_camera())
        test_session.add(view)
        await test_session.commit()

        view.name = "New"
        await test_session.commit()
        await test_session.refresh(view)
        assert view.name == "New"

    @pytest.mark.anyio
    async def test_delete(self, test_session: AsyncSession, test_user: User):
        view = SavedView(user_id=test_user.id, name="ToDelete", camera_position=_camera())
        test_session.add(view)
        await test_session.commit()
        view_id = view.id

        await test_session.delete(view)
        await test_session.commit()

        result = await test_session.execute(
            select(SavedView).where(SavedView.id == view_id)
        )
        assert result.scalar_one_or_none() is None


# -- TrackedObject ------------------------------------------------------------


class TestTrackedObjectCRUD:
    """Insert, read, unique constraints for TrackedObject."""

    @pytest.mark.anyio
    async def test_insert_and_read(self, test_session: AsyncSession, test_user: User):
        obj = TrackedObject(user_id=test_user.id, norad_id=25544)
        test_session.add(obj)
        await test_session.commit()
        await test_session.refresh(obj)

        assert obj.id is not None
        assert obj.norad_id == 25544

    @pytest.mark.anyio
    async def test_auto_created_at(self, test_session: AsyncSession, test_user: User):
        obj = TrackedObject(user_id=test_user.id, norad_id=25544)
        test_session.add(obj)
        await test_session.commit()
        await test_session.refresh(obj)

        assert obj.created_at is not None

    @pytest.mark.anyio
    async def test_is_favorite_defaults_false(
        self, test_session: AsyncSession, test_user: User
    ):
        obj = TrackedObject(user_id=test_user.id, norad_id=25544)
        test_session.add(obj)
        await test_session.commit()
        await test_session.refresh(obj)

        assert obj.is_favorite is False

    @pytest.mark.anyio
    async def test_unique_norad_per_user(self, test_session: AsyncSession, test_user: User):
        o1 = TrackedObject(user_id=test_user.id, norad_id=25544)
        test_session.add(o1)
        await test_session.commit()

        o2 = TrackedObject(user_id=test_user.id, norad_id=25544)
        test_session.add(o2)
        with pytest.raises(IntegrityError):
            await test_session.commit()

    @pytest.mark.anyio
    async def test_custom_label_and_color(self, test_session: AsyncSession, test_user: User):
        obj = TrackedObject(
            user_id=test_user.id,
            norad_id=25544,
            custom_label="ISS",
            custom_color="#00FF00",
        )
        test_session.add(obj)
        await test_session.commit()
        await test_session.refresh(obj)

        assert obj.custom_label == "ISS"
        assert obj.custom_color == "#00FF00"
