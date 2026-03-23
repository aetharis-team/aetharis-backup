"""GDPR service: data export, account deletion, and user purge."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from backend.core.exceptions import DeletionNotRequestedError, NotFoundError
from backend.core.models import ApiKey, User, UserSettings
from backend.modules.cosmic_queries.models import QueryHistory, SavedQuery
from backend.modules.discovery_engine.models import POI, DiscoveryRule, ExternalPOI
from backend.modules.globe_3d.models import SavedView, TrackedObject
from backend.modules.launch_risk.models import RiskAssessment
from backend.shared.formula_models import UserFormulaOverride

if TYPE_CHECKING:
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class GDPRService:
    """Handle GDPR operations: export, soft-delete, cancel, purge."""

    async def export_user_data(self, user_id: uuid.UUID, db: AsyncSession) -> dict[str, Any]:
        """Export all user data as a structured dict."""
        user = await db.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")

        profile = {
            "id": str(user.id),
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat(),
            "consented_at": user.consented_at.isoformat() if user.consented_at else None,
            "newsletter_opt_in": user.newsletter_opt_in,
        }

        api_keys = await self._query_rows(db, ApiKey, user_id, ["id", "name", "created_at"])
        settings = await self._query_rows(db, UserSettings, user_id, ["id", "enabled_modules"])
        query_history = await self._query_rows(
            db,
            QueryHistory,
            user_id,
            ["id", "catalog_type", "catalog_name", "query_params", "result_count", "created_at"],
        )
        saved_queries = await self._query_rows(
            db, SavedQuery, user_id, ["id", "name", "query_params", "created_at"]
        )
        discovery_rules = await self._query_rows(
            db, DiscoveryRule, user_id, ["id", "name", "conditions", "priority", "enabled"]
        )
        pois = await self._query_rows(
            db, POI, user_id, ["id", "source_id", "ra", "dec", "score", "status", "created_at"]
        )
        external_pois = await self._query_rows(
            db, ExternalPOI, user_id, ["id", "source", "external_id", "name", "ra", "dec"]
        )
        risk_assessments = await self._query_rows(
            db,
            RiskAssessment,
            user_id,
            ["id", "launch_site", "target_orbit", "overall_score", "created_at"],
        )
        saved_views = await self._query_rows(
            db, SavedView, user_id, ["id", "name", "camera_position", "is_default"]
        )
        tracked_objects = await self._query_rows(
            db,
            TrackedObject,
            user_id,
            ["id", "norad_id", "custom_label", "custom_color", "is_favorite"],
        )
        formula_overrides = await self._query_rows(
            db,
            UserFormulaOverride,
            user_id,
            ["id", "formula_key", "parameters", "created_at", "updated_at"],
        )

        return {
            "profile": profile,
            "api_keys": api_keys,
            "settings": settings,
            "cosmic_queries": {
                "history": query_history,
                "saved_queries": saved_queries,
            },
            "discovery_engine": {
                "rules": discovery_rules,
                "pois": pois,
                "external_pois": external_pois,
            },
            "launch_risk": {
                "assessments": risk_assessments,
            },
            "globe_3d": {
                "saved_views": saved_views,
                "tracked_objects": tracked_objects,
            },
            "formula_overrides": formula_overrides,
            "exported_at": datetime.now(UTC).isoformat(),
        }

    async def request_deletion(self, user_id: uuid.UUID, db: AsyncSession) -> None:
        """Soft delete: deactivate and mark for deletion."""
        user = await db.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")
        user.is_active = False
        user.deletion_requested_at = datetime.now(UTC)
        await db.commit()

    async def cancel_deletion(self, user_id: uuid.UUID, db: AsyncSession) -> None:
        """Cancel a pending deletion request."""
        user = await db.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")
        if user.deletion_requested_at is None:
            raise DeletionNotRequestedError()
        user.is_active = True
        user.deletion_requested_at = None
        await db.commit()

    async def purge_user(
        self, user_id: uuid.UUID, db: AsyncSession, redis: Redis | None = None
    ) -> None:
        """Hard delete user and all associated data. Clean Redis keys."""
        user = await db.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")
        if user.deletion_requested_at is None:
            raise DeletionNotRequestedError()

        user_email = user.email
        await db.delete(user)
        await db.commit()

        if redis:
            await self._cleanup_redis(user_id, redis, email=user_email)

        logger.info("Purged user %s", user_id)

    async def _cleanup_redis(
        self, user_id: uuid.UUID, redis: Redis, *, email: str | None = None
    ) -> None:
        """Remove usage tracking keys for user (by UUID and legacy email)."""
        patterns = [f"aetharis:usage:{user_id}:*"]
        if email:
            patterns.append(f"aetharis:usage:{email}:*")
        keys: list[bytes] = []
        for pattern in patterns:
            async for key in redis.scan_iter(match=pattern):
                keys.append(key)
        if keys:
            await redis.delete(*keys)

    async def _query_rows(
        self,
        db: AsyncSession,
        model: Any,
        user_id: uuid.UUID,
        fields: list[str],
    ) -> list[dict[str, Any]]:
        """Query all rows for a user and serialize selected fields."""
        result = await db.execute(select(model).where(model.user_id == user_id))
        rows = result.scalars().all()
        out = []
        for row in rows:
            item: dict[str, Any] = {}
            for f in fields:
                val = getattr(row, f, None)
                if isinstance(val, datetime):
                    val = val.isoformat()
                elif isinstance(val, uuid.UUID):
                    val = str(val)
                item[f] = val
            out.append(item)
        return out
