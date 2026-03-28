"""RiskService -- facade for launch risk assessment.

Thin orchestration layer: formula loading, delegation to risk_calculator
(pure calculations), orbital_data (I/O), and assessment_repository (CRUD).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from backend.core.exceptions import NotFoundError
from backend.modules.launch_risk.assessment_repository import AssessmentRepository
from backend.modules.launch_risk.orbital_data import OrbitalDataService
from backend.modules.launch_risk.risk_calculator import (
    assess_launch_risk,
    calculate_collision_probability,
    calculate_orbital_density,
    calculate_risk_factors,
    generate_optimal_windows,
    generate_recommendations,
    generate_trajectory_points,
    get_risk_level,
)
from backend.shared.formula_provider import FormulaProvider
from backend.shared.orbital.calculations import detect_object_type

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.launch_risk.models import RiskAssessment
    from backend.modules.launch_risk.schemas import (
        AssessmentHistoryResponse,
        LaunchSitesResponse,
        TargetOrbitsResponse,
    )
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


# -- Pure helpers (no I/O) ---------------------------------------------------


def _normalize_recommendations(recs: list[Any]) -> list[dict[str, Any]]:
    """Normalize stored recommendations to current schema format."""
    from backend.modules.launch_risk.schemas import RecommendationSchema

    structured: list[dict[str, Any]] = []
    for r in recs:
        if isinstance(r, dict) and "key" in r:
            structured.append(RecommendationSchema(**r).model_dump())
        else:
            structured.append(
                {"key": "legacy", "text": str(r), "urgency": "nominal", "type": "general"}
            )
    return structured


def _normalize_high_risk_objects(raw_hro: list[Any]) -> list[Any]:
    """Normalize legacy high_risk_objects: rename 'object_name' -> 'name'."""
    normalized: list[Any] = []
    for obj in raw_hro:
        if isinstance(obj, dict) and "object_name" in obj and "name" not in obj:
            obj = {("name" if k == "object_name" else k): v for k, v in obj.items()}
        normalized.append(obj)
    return normalized


class RiskService:
    """Launch risk assessment service -- facade + CRUD."""

    def __init__(
        self, db: AsyncSession, cache: RedisCache, formulas: FormulaProvider | None = None
    ) -> None:
        self._db = db
        self._cache = cache
        self._formulas = formulas
        self._orbital = OrbitalDataService(db, cache)
        self._assessments = AssessmentRepository(db)

    # -- Sync metadata (provenance) --------------------------------------------

    async def _read_last_sync_timestamp(self, source: str) -> datetime | None:
        """Read last successful sync timestamp from Redis metadata (#534).

        Returns the parsed UTC datetime, or None if no metadata is available.
        """
        from backend.shared.data_sources.sync_service import SYNC_METADATA_SOURCE

        try:
            metadata = await self._cache.get(SYNC_METADATA_SOURCE, f"last_sync:{source}")
            if metadata and isinstance(metadata, dict) and metadata.get("timestamp"):
                ts = metadata["timestamp"]
                from datetime import datetime as dt

                return dt.fromisoformat(ts)
        except Exception:
            logger.warning("Failed to read sync metadata for %s", source, exc_info=True)
        return None

    # -- Re-exports: calculation functions (backward compat) ------------------

    get_risk_level = staticmethod(get_risk_level)
    calculate_orbital_density = staticmethod(calculate_orbital_density)
    generate_trajectory_points = staticmethod(generate_trajectory_points)
    calculate_collision_probability = staticmethod(calculate_collision_probability)
    calculate_risk_factors = staticmethod(calculate_risk_factors)
    generate_recommendations = staticmethod(generate_recommendations)
    generate_optimal_windows = staticmethod(generate_optimal_windows)
    assess_launch_risk = staticmethod(assess_launch_risk)
    detect_object_type = staticmethod(detect_object_type)
    # -- Re-exports: orbital data static methods ------------------------------

    get_satellite_position = staticmethod(OrbitalDataService.get_satellite_position)

    # -- Config lists (no I/O) ------------------------------------------------

    def list_sites(self) -> LaunchSitesResponse:
        """List all launch sites from static config."""
        from backend.modules.launch_risk.config import LAUNCH_SITES
        from backend.modules.launch_risk.schemas import LaunchSiteSchema, LaunchSitesResponse

        sites = [LaunchSiteSchema(name=name, **data) for name, data in LAUNCH_SITES.items()]
        return LaunchSitesResponse(sites=sites, count=len(sites))

    def list_orbits(self) -> TargetOrbitsResponse:
        """List all target orbit regimes from static config."""
        from backend.modules.launch_risk.config import TARGET_ORBITS
        from backend.modules.launch_risk.schemas import TargetOrbitSchema, TargetOrbitsResponse

        orbits = [TargetOrbitSchema(name=name, **data) for name, data in TARGET_ORBITS.items()]
        return TargetOrbitsResponse(orbits=orbits, count=len(orbits))

    def get_site(self, name: str) -> dict[str, Any]:
        """Get details for a specific launch site."""
        from backend.modules.launch_risk.config import get_site_details

        details = get_site_details(name)
        if details is None:
            raise NotFoundError(f"Launch site '{name}' not found")
        return details

    def get_orbit(self, name: str) -> dict[str, Any]:
        """Get details for a specific target orbit."""
        from backend.modules.launch_risk.config import get_orbit_details

        details = get_orbit_details(name)
        if details is None:
            raise NotFoundError(f"Target orbit '{name}' not found")
        return details

    # -- Delegation: orbital data instance methods ----------------------------

    async def fetch_and_filter_orbital_data(
        self,
        orbit_details: dict[str, Any],
        launch_dt: datetime,
        *,
        limit: int = 200,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        return await self._orbital.fetch_and_filter_orbital_data(
            orbit_details, launch_dt, limit=limit
        )

    async def filter_orbital_objects(
        self,
        *,
        alt_min: float,
        alt_max: float,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        return await self._orbital.filter_orbital_objects(
            alt_min=alt_min, alt_max=alt_max, limit=limit
        )

    async def get_orbital_data(
        self,
        *,
        orbit_name: str | None = None,
        alt_min: float | None = None,
        alt_max: float | None = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        """Resolve altitude range, filter orbital objects, and aggregate by type."""
        from backend.core.exceptions import DomainValidationError
        from backend.modules.launch_risk.config import get_orbit_details
        from backend.shared.schemas import DataProvenance

        if orbit_name:
            details = get_orbit_details(orbit_name)
            if details is None:
                raise DomainValidationError(f"Unknown orbit: {orbit_name}")
            min_alt = details["alt_min"] - 100
            max_alt = details["alt_max"] + 100
        elif alt_min is not None and alt_max is not None:
            min_alt, max_alt = alt_min, alt_max
        else:
            min_alt, max_alt = 200, 2000

        filtered = await self.filter_orbital_objects(alt_min=min_alt, alt_max=max_alt, limit=limit)

        fetched_at = await self._read_last_sync_timestamp("celestrak")
        provenance = DataProvenance(
            source="celestrak",
            fetched_at=fetched_at,
            cache_age_seconds=None,
            is_stale=False,
        )

        if not filtered:
            return {
                "success": False,
                "objects": [],
                "filtered_count": 0,
                "by_type": {},
                "provenance": provenance.model_dump(mode="json"),
            }

        by_type: dict[str, int] = {}
        for obj in filtered:
            obj_type = obj.get("object_type", "PAYLOAD")
            by_type[obj_type] = by_type.get(obj_type, 0) + 1

        return {
            "success": True,
            "objects": filtered,
            "filtered_count": len(filtered),
            "by_type": by_type,
            "provenance": provenance.model_dump(mode="json"),
        }

    async def run_assessment(
        self,
        *,
        launch_site: str,
        target_orbit: str,
        launch_datetime_str: str | None = None,
        custom_altitude_km: float | None = None,
        custom_inclination_deg: float | None = None,
        user_id: Any,
    ) -> dict[str, Any]:
        """Run a full launch risk assessment: validate, compute, persist."""
        from datetime import UTC, datetime

        from backend.core.exceptions import DomainValidationError, NotFoundError
        from backend.modules.launch_risk.config import get_site_details, resolve_orbit_details
        from backend.modules.launch_risk.schemas import RiskFactorsSchema

        site_details = get_site_details(launch_site)
        if site_details is None:
            raise NotFoundError(f"Unknown launch site: {launch_site}")

        if target_orbit == "custom" and (
            custom_altitude_km is None or custom_inclination_deg is None
        ):
            raise DomainValidationError(
                "Custom orbit requires custom_altitude_km and custom_inclination_deg"
            )
        orbit_details = resolve_orbit_details(
            target_orbit, custom_altitude_km, custom_inclination_deg
        )
        if orbit_details is None:
            raise NotFoundError(f"Unknown target orbit: {target_orbit}")

        if launch_datetime_str:
            try:
                launch_dt = datetime.fromisoformat(launch_datetime_str.replace("Z", "+00:00"))
            except ValueError as exc:
                raise DomainValidationError(f"Invalid datetime format: {exc}") from exc
        else:
            launch_dt = datetime.now(UTC)

        await self.load_formulas()
        space_objects, data_warnings = await self.fetch_and_filter_orbital_data(
            orbit_details, launch_dt
        )

        if not space_objects and data_warnings:
            from backend.core.exceptions import ServiceUnavailableError

            raise ServiceUnavailableError(
                "Risk assessment unavailable: orbital data could not be retrieved"
            )

        result = RiskService.assess_launch_risk(
            site_details, orbit_details, launch_dt, space_objects, formulas=self.formulas
        )

        try:
            await self.save_assessment(
                result=result,
                user_id=user_id,
                launch_site=launch_site,
                target_orbit=target_orbit,
                launch_datetime=launch_datetime_str,
                data_warnings=data_warnings,
            )
        except Exception:
            logger.exception(
                "Failed to persist risk assessment: user=%s site=%s orbit=%s (result still returned)",
                user_id,
                launch_site,
                target_orbit,
            )

        from backend.shared.schemas import DataProvenance

        rf = result["risk_factors"]
        provenance = DataProvenance(
            source="computed",
            fetched_at=None,
            cache_age_seconds=None,
            is_stale=False,
        )
        return {
            "overall_score": result["overall_risk_score"],
            "risk_level": result["risk_level"],
            "success_probability": result["success_probability"],
            "collision_probability": result["collision_probability"],
            "conjunction_events": result["conjunction_events"],
            "risk_factors": RiskFactorsSchema(**rf).model_dump(),
            "high_risk_objects": result["high_risk_objects"],
            "recommendations": result["recommendations"],
            "optimal_windows": result["optimal_windows"],
            "density_analysis": result["density_analysis"],
            "data_warnings": data_warnings,
            "provenance": provenance.model_dump(mode="json"),
        }

    async def list_tle_categories(self) -> dict[str, Any]:
        """Return available TLE categories from Celestrak."""
        from backend.shared.data_sources.celestrak import SATELLITE_CATEGORIES

        return {"categories": SATELLITE_CATEGORIES}

    async def get_tle_by_category(
        self, category: str, limit: int, offset: int = 0
    ) -> dict[str, Any]:
        """Fetch TLE data for a category, with warning if source is down."""
        from backend.core.exceptions import NotFoundError
        from backend.shared.data_sources.celestrak import SATELLITE_CATEGORIES
        from backend.shared.schemas import DataProvenance

        if category not in SATELLITE_CATEGORIES:
            raise NotFoundError(f"TLE category '{category}' not found")
        result = await self._orbital.get_tle_by_category(category, limit, offset=offset)
        if result["count"] == 0:
            health = await self._orbital.get_data_sources_status()
            celestrak_info = health.get("celestrak")
            if celestrak_info and not getattr(celestrak_info, "available", True):
                result["warning"] = "Data source (Celestrak) is currently unavailable"
        # TLE data is sourced from the local DB (originally fetched from Celestrak)
        provenance = DataProvenance(
            source="celestrak",
            fetched_at=None,
            cache_age_seconds=None,
            is_stale=False,
        )
        result["provenance"] = provenance.model_dump(mode="json")
        return result

    def get_spacetrack_status(self) -> dict[str, Any]:
        return self._orbital.get_spacetrack_status()

    async def get_spacetrack_objects(self, *, limit: int = 200) -> dict[str, Any]:
        return await self._orbital.get_spacetrack_objects(limit=limit)

    async def get_data_sources_status(self) -> dict[str, Any]:
        return await self._orbital.get_data_sources_status()

    # -- Formula loading ------------------------------------------------------

    async def load_formulas(self, module: str = "launch_risk") -> None:
        """Load formula coefficients into this service instance."""
        provider = FormulaProvider(db=self._db)
        await provider.load(module)
        self._formulas = provider

    @property
    def formulas(self) -> FormulaProvider | None:
        return self._formulas

    # -- Assessment CRUD (delegated to AssessmentRepository) -------------------

    async def list_assessments(
        self, user_id: Any, *, limit: int = 20, offset: int = 0
    ) -> AssessmentHistoryResponse:
        """List past risk assessments for a user."""
        from backend.modules.launch_risk.schemas import (
            AssessmentHistoryItem,
            AssessmentHistoryResponse,
        )

        rows, total = await self._assessments.list(user_id, limit=limit, offset=offset)
        items = [
            AssessmentHistoryItem(
                id=str(row.id),
                launch_site=row.launch_site,
                target_orbit=row.target_orbit,
                overall_score=row.overall_score,
                risk_level=row.risk_level,
                created_at=row.created_at.isoformat(),
            )
            for row in rows
        ]
        return AssessmentHistoryResponse(items=items, total=total)

    async def get_assessment(self, assessment_id: str, user_id: Any) -> dict[str, Any]:
        """Get a specific past assessment by ID."""
        row = await self._assessments.get(assessment_id, user_id)
        return {
            "id": str(row.id),
            "launch_site": row.launch_site,
            "target_orbit": row.target_orbit,
            "created_at": row.created_at.isoformat(),
            "overall_score": row.overall_score,
            "risk_level": row.risk_level,
            "success_probability": row.success_probability,
            "collision_probability": row.collision_probability,
            "conjunction_events": row.conjunction_events,
            "risk_factors": row.risk_factors,
            "high_risk_objects": _normalize_high_risk_objects(row.high_risk_objects or []),
            "recommendations": _normalize_recommendations(row.recommendations or []),
            "optimal_windows": row.optimal_windows,
            "density_analysis": row.density_analysis,
            "data_warnings": row.data_warnings or [],
        }

    async def delete_assessment(self, assessment_id: str, user_id: Any) -> None:
        """Delete a past assessment."""
        await self._assessments.delete(assessment_id, user_id)

    async def save_assessment(
        self,
        *,
        result: dict[str, Any],
        user_id: Any,
        launch_site: str,
        target_orbit: str,
        launch_datetime: str | None = None,
        data_warnings: list[str] | None = None,
    ) -> RiskAssessment:
        """Persist a risk assessment result to DB."""
        return await self._assessments.save(
            result=result,
            user_id=user_id,
            launch_site=launch_site,
            target_orbit=target_orbit,
            launch_datetime=launch_datetime,
            data_warnings=data_warnings,
        )
