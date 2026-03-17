"""RiskService -- launch risk assessment with 5-factor model.

Ported from App-RefactorV3/src/services/launch/risk_calculator.py.
Key correction: collision probability scoring uses log-scale (NASA CARA).
"""

from __future__ import annotations

import asyncio
import logging
import math
import uuid as uuid_mod
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import numpy as np
from sgp4.api import WGS84, Satrec
from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select

from backend.core.exceptions import ServiceUnavailableError
from backend.modules.launch_risk.models import RiskAssessment
from backend.shared.data_sources.celestrak import TLE_CATEGORIES, fetch_tle
from backend.shared.data_sources.spacetrack import SpaceTrackClient
from backend.shared.formula_provider import FormulaProvider
from backend.shared.orbital.calculations import get_altitude_from_tle
from backend.shared.orbital.propagator import datetime_to_jd, teme_to_geodetic

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


# -- Internal dataclass -------------------------------------------------------


@dataclass
class _RiskFactors:
    """Breakdown of risk factors (each 0-max_points)."""

    debris_density: float = 0.0  # 0-25
    collision_probability: float = 0.0  # 0-30
    conjunction_events: float = 0.0  # 0-20
    orbital_congestion: float = 0.0  # 0-15
    temporal: float = 0.0  # 0-10

    @property
    def total(self) -> float:
        return (
            self.debris_density
            + self.collision_probability
            + self.conjunction_events
            + self.orbital_congestion
            + self.temporal
        )

    def to_dict(self) -> dict[str, float]:
        return {
            "debris_density": round(self.debris_density, 1),
            "collision_probability": round(self.collision_probability, 1),
            "conjunction_events": round(self.conjunction_events, 1),
            "orbital_congestion": round(self.orbital_congestion, 1),
            "temporal": round(self.temporal, 1),
            "total": round(self.total, 1),
        }


# -- Service ------------------------------------------------------------------


def _fc(formulas: FormulaProvider | None, key: str, param: str, default: Any) -> Any:
    """Get coefficient from FormulaProvider or return default."""
    if formulas is not None:
        return formulas.get_coefficient(key, param, default)
    return default


class RiskService:
    """Launch risk assessment service."""

    def __init__(
        self, db: AsyncSession, cache: RedisCache, formulas: FormulaProvider | None = None
    ) -> None:
        self._db = db
        self._cache = cache
        self._formulas = formulas

    # -- Risk level -----------------------------------------------------------

    @staticmethod
    def get_risk_level(score: float, formulas: FormulaProvider | None = None) -> str:
        """Determine risk level from score."""
        k = "launch_risk.risk_level_thresholds"
        low = _fc(formulas, k, "low", 20)
        medium = _fc(formulas, k, "medium", 40)
        high = _fc(formulas, k, "high", 60)
        if score < low:
            return "Low"
        if score < medium:
            return "Medium"
        if score < high:
            return "High"
        return "Critical"

    # -- Orbital density ------------------------------------------------------

    @staticmethod
    def calculate_orbital_density(
        objects: list[dict[str, Any]], alt_min: float, alt_max: float
    ) -> dict[str, Any]:
        """Calculate debris/satellite density in target orbital shell."""
        if not objects:
            return {
                "total_objects": 0,
                "debris_count": 0,
                "satellite_count": 0,
                "rocket_body_count": 0,
                "density_per_1000km3": 0,
                "risk_level": "unknown",
                "data_available": False,
            }

        debris_count = sum(1 for o in objects if o.get("object_type") == "DEBRIS")
        rocket_count = sum(1 for o in objects if o.get("object_type") == "ROCKET BODY")
        payload_count = sum(1 for o in objects if o.get("object_type") == "PAYLOAD")

        r_inner = 6371 + alt_min
        r_outer = 6371 + alt_max
        volume = (4 / 3) * math.pi * (r_outer**3 - r_inner**3)

        density = (len(objects) / volume) * 1000 if volume > 0 else 0

        if density < 0.001:
            risk_level = "low"
        elif density < 0.01:
            risk_level = "moderate"
        elif density < 0.1:
            risk_level = "elevated"
        else:
            risk_level = "high"

        return {
            "total_objects": len(objects),
            "debris_count": debris_count,
            "rocket_body_count": rocket_count,
            "satellite_count": payload_count,
            "altitude_band": f"{alt_min}-{alt_max} km",
            "shell_volume_km3": round(volume, 0),
            "density_per_1000km3": round(density, 6),
            "risk_level": risk_level,
            "data_available": True,
        }

    # -- Trajectory -----------------------------------------------------------

    @staticmethod
    def generate_trajectory_points(
        launch_site: dict[str, Any],
        target_orbit: dict[str, Any],
        num_points: int = 30,
    ) -> list[dict[str, Any]]:
        """Generate simplified launch ascent trajectory points."""
        lat = launch_site.get("lat", 0)
        lon = launch_site.get("lon", 0)
        target_alt = (target_orbit.get("alt_min", 400) + target_orbit.get("alt_max", 450)) / 2
        inc = target_orbit.get("typical_inc", 51.6)

        # Launch azimuth from inclination geometry
        cos_lat = math.cos(math.radians(lat))
        if inc > abs(lat) and abs(cos_lat) > 0.001:
            cos_inc = math.cos(math.radians(inc))
            asin_arg = max(-1, min(1, cos_inc / cos_lat))
            launch_azimuth = 90 - math.degrees(math.asin(asin_arg))
        else:
            launch_azimuth = 90

        if num_points < 2:
            return [{"phase": "ascent", "time_seconds": 0, "lat": lat, "lon": lon, "alt_km": 0}]

        trajectory: list[dict[str, Any]] = []
        for i in range(num_points):
            t = i / (num_points - 1)

            # Exponential altitude profile
            alt = target_alt * (1 - math.exp(-3 * t))

            # Downrange distance
            downrange = t * 500

            delta_lat = (downrange / 111) * math.cos(math.radians(launch_azimuth))
            cos_lat_local = math.cos(math.radians(lat))
            if abs(cos_lat_local) < 0.01:
                delta_lon = 0.0
            else:
                delta_lon = (
                    (downrange / 111) * math.sin(math.radians(launch_azimuth)) / cos_lat_local
                )

            trajectory.append(
                {
                    "phase": "ascent",
                    "time_seconds": int(t * 600),
                    "lat": lat + delta_lat,
                    "lon": lon + delta_lon,
                    "alt_km": alt,
                }
            )

        return trajectory

    # -- Collision probability ------------------------------------------------

    @staticmethod
    def _calculate_keplerian_conjunction(
        trajectory: list[dict[str, Any]],
        valid_objects: list[dict[str, Any]],
        obj_lats: np.ndarray,
        obj_lons: np.ndarray,
        obj_alts: np.ndarray,
        threshold_km: float,
    ) -> list[dict[str, Any]]:
        """Vectorized Keplerian conjunction scan along a trajectory."""
        close_approaches: list[dict[str, Any]] = []
        for pt in trajectory:
            lat_diffs = np.abs(obj_lats - pt["lat"]) * 111
            lon_diffs = np.abs(obj_lons - pt["lon"]) * 111 * np.cos(np.radians(pt["lat"]))
            alt_diffs = np.abs(obj_alts - pt["alt_km"])
            distances = np.sqrt(lat_diffs**2 + lon_diffs**2 + alt_diffs**2)

            close_idx = np.where(distances < threshold_km)[0]
            for idx in close_idx:
                dist_km = _safe_float(distances[idx])
                risk_level = "critical" if dist_km < 1 else "high" if dist_km < 5 else "moderate"
                close_approaches.append(
                    {
                        "name": valid_objects[idx].get("name", "Unknown"),
                        "object_type": valid_objects[idx].get("object_type", "Unknown"),
                        "norad_id": valid_objects[idx].get("norad_id", 0),
                        "distance_km": round(dist_km, 2),
                        "object_alt_km": round(_safe_float(valid_objects[idx].get("alt_km")), 0),
                        "trajectory_alt_km": round(_safe_float(pt["alt_km"]), 0),
                        "risk_level": risk_level,
                    }
                )
        return close_approaches

    @staticmethod
    def calculate_collision_probability(
        launch_site: dict[str, Any],
        target_orbit: dict[str, Any],
        space_objects: list[dict[str, Any]],
        threshold_km: float = 20.0,
    ) -> tuple[float, list[dict[str, Any]]]:
        """Calculate collision probability during launch ascent (vectorized)."""
        if not space_objects:
            return 1e-8, []

        valid = [
            obj
            for obj in space_objects
            if obj.get("lat") is not None
            and obj.get("lon") is not None
            and obj.get("alt_km") is not None
        ]
        if not valid:
            return 1e-8, []

        obj_lats = np.array([o["lat"] for o in valid])
        obj_lons = np.array([o["lon"] for o in valid])
        obj_alts = np.array([o["alt_km"] for o in valid])

        trajectory = RiskService.generate_trajectory_points(launch_site, target_orbit)
        close_approaches = RiskService._calculate_keplerian_conjunction(
            trajectory, valid, obj_lats, obj_lons, obj_alts, threshold_km
        )

        # Deduplicate by NORAD ID (keep closest)
        close_approaches.sort(key=lambda x: x["distance_km"])
        seen: set[int] = set()
        unique: list[dict[str, Any]] = []
        for ca in close_approaches:
            if ca["norad_id"] not in seen:
                seen.add(ca["norad_id"])
                unique.append(ca)

        # Probability from approaches
        if not unique:
            prob = 1e-8
        else:
            risk_sum = sum(1 / (max(ca["distance_km"], 0.1) + 0.1) for ca in unique)
            prob = float(min(risk_sum * 0.1, 99.9))

        return prob, unique[:20]

    # -- Risk factors ---------------------------------------------------------

    @staticmethod
    def calculate_risk_factors(
        density_analysis: dict[str, Any],
        collision_prob: float,
        close_approaches: list[dict[str, Any]],
        launch_hour: int,
        formulas: FormulaProvider | None = None,
    ) -> _RiskFactors:
        """Calculate the 5 risk factors with log-scale Pc scoring."""
        factors = _RiskFactors()

        # 1. Debris density (0-25)
        density = density_analysis.get("density_per_1000km3", 0)
        dd_k = _fc(formulas, "launch_risk.debris_density_scale", "k", 2500)
        dd_max = _fc(formulas, "launch_risk.debris_density_scale", "max_score", 25)
        factors.debris_density = min(density * dd_k, dd_max)

        # 2. Collision probability (0-30) -- LOG SCALE (NASA CARA correction)
        cp_k = _fc(formulas, "launch_risk.collision_prob_scale_log", "k", 3)
        cp_floor = _fc(formulas, "launch_risk.collision_prob_scale_log", "floor", 1e-10)
        cp_floor = max(cp_floor, 1e-20)
        cp_max = _fc(formulas, "launch_risk.collision_prob_scale_log", "max_score", 30)
        clamped_prob = max(collision_prob, cp_floor)
        log_val = math.log10(clamped_prob)
        factors.collision_probability = min(max(0, cp_max + log_val * cp_k), cp_max)

        # 3. Conjunction events (0-20)
        ce_k = _fc(formulas, "launch_risk.conjunction_events_scale", "k", 2)
        ce_max = _fc(formulas, "launch_risk.conjunction_events_scale", "max_score", 20)
        factors.conjunction_events = min(len(close_approaches) * ce_k, ce_max)

        # 4. Orbital congestion (0-15)
        oc_div = _fc(formulas, "launch_risk.orbital_congestion_scale", "divisor", 10)
        oc_div = max(oc_div, 1)
        oc_max = _fc(formulas, "launch_risk.orbital_congestion_scale", "max_score", 15)
        total_objects = density_analysis.get("total_objects", 0)
        factors.orbital_congestion = min(total_objects / oc_div, oc_max)

        # 5. Temporal factor (0-10) -- heuristic
        t_day = _fc(formulas, "launch_risk.temporal_factor", "day", 6)
        t_night = _fc(formulas, "launch_risk.temporal_factor", "night", 3)
        t_start = _fc(formulas, "launch_risk.temporal_factor", "start", 6)
        t_end = _fc(formulas, "launch_risk.temporal_factor", "end", 18)
        if t_start <= t_end:
            in_day_range = t_start <= launch_hour <= t_end
        else:
            in_day_range = launch_hour >= t_start or launch_hour <= t_end
        factors.temporal = t_day if in_day_range else t_night

        return factors

    # -- Recommendations ------------------------------------------------------

    @staticmethod
    def _check_threshold_recommendations(
        risk_factors: _RiskFactors,
        density_analysis: dict[str, Any],
        close_approaches: list[dict[str, Any]],
        formulas: FormulaProvider | None,
    ) -> list[dict[str, Any]]:
        """Check factor thresholds and emit specific recommendations."""
        recs: list[dict[str, Any]] = []
        rk = "launch_risk.rec_thresholds"
        debris_t = _fc(formulas, rk, "debris", 15)
        conj_t = _fc(formulas, rk, "conj", 5)
        coll_t = _fc(formulas, rk, "coll", 10)
        count_t = _fc(formulas, rk, "count", 50)

        if risk_factors.debris_density > debris_t:
            recs.append(
                {
                    "key": "altitudeAdjustment",
                    "text": "Consider altitude adjustment to reduce debris exposure",
                    "urgency": "warning",
                    "type": "avoidance",
                    "delta_v_ms": round(risk_factors.debris_density * 0.15, 1),
                    "timing": "T-2h",
                }
            )

        if len(close_approaches) > conj_t:
            recs.append(
                {
                    "key": "monitorObjects",
                    "text": f"Monitor {len(close_approaches)} tracked objects with close approach potential",
                    "urgency": "caution",
                    "type": "monitoring",
                    "count": len(close_approaches),
                }
            )

        if risk_factors.collision_probability > coll_t:
            recs.append(
                {
                    "key": "conjunctionAssessment",
                    "text": "Recommend detailed conjunction assessment with 18 SDS data",
                    "urgency": "warning",
                    "type": "assessment",
                    "delta_v_ms": round(risk_factors.collision_probability * 0.05, 1),
                    "timing": "T-4h",
                }
            )

        debris_count = density_analysis.get("debris_count", 0)
        if debris_count > count_t:
            recs.append(
                {
                    "key": "highDebris",
                    "text": "High debris population in target orbit - consider collision avoidance maneuver capability",
                    "urgency": "critical",
                    "type": "avoidance",
                    "delta_v_ms": round(min(debris_count * 0.02, 5.0), 1),
                    "timing": "T-30min",
                }
            )

        return recs

    @staticmethod
    def _get_risk_level_recommendation(
        overall_score: float,
        formulas: FormulaProvider | None,
    ) -> dict[str, Any]:
        """Return a single recommendation based on overall risk level."""
        rlk = "launch_risk.risk_level_thresholds"
        low_t = _fc(formulas, rlk, "low", 20)
        med_t = _fc(formulas, rlk, "medium", 40)
        high_t = _fc(formulas, rlk, "high", 60)

        if overall_score < low_t:
            return {
                "key": "nominal",
                "text": "Launch conditions nominal - proceed with standard protocols",
                "urgency": "nominal",
                "type": "general",
            }
        if overall_score < med_t:
            return {
                "key": "elevatedAwareness",
                "text": "Elevated awareness recommended - monitor conjunction warnings",
                "urgency": "caution",
                "type": "monitoring",
            }
        if overall_score < high_t:
            return {
                "key": "windowOptimization",
                "text": "Consider launch window optimization to reduce risk",
                "urgency": "warning",
                "type": "avoidance",
                "timing": "T-6h",
            }
        return {
            "key": "highRisk",
            "text": "High risk conditions - recommend launch delay for detailed analysis",
            "urgency": "critical",
            "type": "assessment",
        }

    @staticmethod
    def generate_recommendations(
        risk_factors: _RiskFactors,
        density_analysis: dict[str, Any],
        close_approaches: list[dict[str, Any]],
        overall_score: float,
        formulas: FormulaProvider | None = None,
    ) -> list[dict[str, Any]]:
        """Generate structured safety recommendations based on analysis."""
        recommendations = RiskService._check_threshold_recommendations(
            risk_factors, density_analysis, close_approaches, formulas
        )
        recommendations.append(RiskService._get_risk_level_recommendation(overall_score, formulas))
        return recommendations

    # -- Optimal windows ------------------------------------------------------

    @staticmethod
    def generate_optimal_windows(
        base_hour: int,
        overall_risk: float,
        hours_ahead: int = 72,
        interval_hours: int = 4,
    ) -> list[dict[str, Any]]:
        """Generate suggested launch windows over 72h."""
        from datetime import timedelta

        base_dt = datetime.now(UTC).replace(hour=base_hour, minute=0, second=0, microsecond=0)
        num_windows = hours_ahead // interval_hours
        windows: list[dict[str, Any]] = []

        for i in range(num_windows):
            window_dt = base_dt + timedelta(hours=i * interval_hours)
            window_hour = window_dt.hour
            day_offset = i * interval_hours // 24

            hour_factor = 1.1 if 6 <= window_hour <= 18 else 0.9
            day_factor = 1.0 + (day_offset * 0.02)
            variation = 0.15 * math.sin(i * 0.5)
            window_risk = max(
                0, min(overall_risk * hour_factor * day_factor * (1 + variation), 100)
            )

            if window_risk < overall_risk * 0.85:
                rec = "optimal"
            elif window_risk < overall_risk:
                rec = "preferred"
            elif window_risk < overall_risk * 1.15:
                rec = "acceptable"
            else:
                rec = "elevated"

            label = (
                "Today"
                if day_offset == 0
                else "Tomorrow"
                if day_offset == 1
                else f"Day {day_offset + 1}"
            )

            windows.append(
                {
                    "window_datetime": window_dt.isoformat(),
                    "window_hour_utc": window_hour,
                    "day_offset": day_offset,
                    "day_label": label,
                    "hours_from_now": i * interval_hours,
                    "risk_score": round(window_risk, 1),
                    "risk_level": RiskService.get_risk_level(window_risk),
                    "recommendation": rec,
                }
            )

        windows.sort(key=lambda x: x["risk_score"])
        for i, window in enumerate(windows):
            window["is_best"] = i < 3
            window["rank"] = i + 1 if i < 3 else None

        return windows

    # -- Main orchestrator ----------------------------------------------------

    @staticmethod
    def assess_launch_risk(
        launch_site: dict[str, Any],
        target_orbit: dict[str, Any],
        launch_datetime: datetime,
        space_objects: list[dict[str, Any]],
        formulas: FormulaProvider | None = None,
    ) -> dict[str, Any]:
        """Perform comprehensive launch risk assessment."""
        alt_min = target_orbit.get("alt_min", 350)
        alt_max = target_orbit.get("alt_max", 450)

        density_analysis = RiskService.calculate_orbital_density(space_objects, alt_min, alt_max)

        threshold = _fc(formulas, "launch_risk.conjunction_threshold_km", "threshold", 20.0)
        collision_prob, close_approaches = RiskService.calculate_collision_probability(
            launch_site, target_orbit, space_objects, threshold_km=threshold
        )

        launch_hour = launch_datetime.hour if launch_datetime else 12
        risk_factors = RiskService.calculate_risk_factors(
            density_analysis,
            collision_prob,
            close_approaches,
            launch_hour,
            formulas=formulas,
        )

        overall_risk = min(max(risk_factors.total, 0), 100)
        risk_level = RiskService.get_risk_level(overall_risk, formulas=formulas)

        base_success = 100 - overall_risk
        sp_factor = _fc(formulas, "launch_risk.success_probability_cap", "factor", 0.98)
        sp_cap = _fc(formulas, "launch_risk.success_probability_cap", "cap", 99.5)
        sp_floor = _fc(formulas, "launch_risk.success_probability_cap", "floor", 50)
        success_probability = max(min(base_success * sp_factor, sp_cap), sp_floor)
        success_probability = max(min(success_probability, 100.0), 0.0)

        recommendations = RiskService.generate_recommendations(
            risk_factors,
            density_analysis,
            close_approaches,
            overall_risk,
            formulas=formulas,
        )

        optimal_windows = RiskService.generate_optimal_windows(
            launch_hour, overall_risk, hours_ahead=72, interval_hours=4
        )

        return {
            "overall_risk_score": round(overall_risk, 1),
            "risk_level": risk_level,
            "success_probability": round(success_probability, 1),
            "collision_probability": round(collision_prob, 8),
            "conjunction_events": len(close_approaches),
            "risk_factors": risk_factors.to_dict(),
            "high_risk_objects": close_approaches[:10],
            "recommendations": recommendations,
            "optimal_windows": optimal_windows,
            "density_analysis": density_analysis,
        }

    # -- Orbital data ----------------------------------------------------------

    @staticmethod
    def get_satellite_position(
        tle1: str, tle2: str, dt: datetime
    ) -> tuple[float, float, float] | None:
        """Propagate TLE to get (lat, lon, alt_km) at a given time via SGP4."""
        try:
            sat = Satrec.twoline2rv(tle1, tle2, WGS84)
            jd, fr = datetime_to_jd(dt)
            e, r, _v = sat.sgp4(jd, fr)
            if e != 0:
                return None
            return teme_to_geodetic(r, dt)
        except Exception:
            return None

    @staticmethod
    def detect_object_type(name: str) -> str:
        """Heuristic type detection from satellite name."""
        upper = name.upper()
        if " DEB" in upper:
            return "DEBRIS"
        if " R/B" in upper:
            return "ROCKET BODY"
        return "PAYLOAD"

    async def fetch_and_filter_orbital_data(
        self,
        orbit_details: dict[str, Any],
        launch_dt: datetime,
        *,
        limit: int = 200,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Fetch TLE data and filter/propagate to the target altitude band.

        Returns (space_objects, data_warnings).
        """
        data_warnings: list[str] = []
        try:
            satellites = await fetch_tle(self._cache, category="active", limit=limit)
            if not satellites:
                data_warnings.append(
                    "TLE data unavailable: no satellite data returned from Celestrak"
                )
                return [], data_warnings

            f_alt_min = orbit_details["alt_min"]
            f_alt_max = orbit_details["alt_max"]

            def _propagate_all() -> list[dict[str, Any]]:
                results: list[dict[str, Any]] = []
                for sat in satellites:
                    pos = RiskService.get_satellite_position(
                        sat.tle_line1, sat.tle_line2, launch_dt
                    )
                    if pos is None:
                        continue
                    lat, lon, alt_km = pos
                    if (f_alt_min - 150) <= alt_km <= (f_alt_max + 150):
                        obj = sat.to_dict()
                        obj["alt_km"] = round(alt_km, 1)
                        obj["lat"] = round(lat, 4)
                        obj["lon"] = round(lon, 4)
                        obj["object_type"] = RiskService.detect_object_type(sat.name)
                        results.append(obj)
                return results

            loop = asyncio.get_running_loop()
            space_objects = await loop.run_in_executor(None, _propagate_all)
            return space_objects, data_warnings
        except Exception as exc:
            logger.warning("Failed to fetch/propagate TLE data for risk assessment: %s", exc)
            data_warnings.append(f"TLE data unavailable: {exc}")
            return [], data_warnings

    async def filter_orbital_objects(
        self,
        *,
        alt_min: float,
        alt_max: float,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """Fetch and filter objects by altitude (for orbital-data endpoint)."""
        try:
            satellites = await fetch_tle(self._cache, category="active", limit=limit)
        except Exception as exc:
            logger.error("Failed to fetch TLE data: %s", exc)
            return []

        filtered: list[dict[str, Any]] = []
        for sat in satellites:
            alt = get_altitude_from_tle(sat.tle_line2)
            if alt is not None and alt_min <= alt <= alt_max:
                obj = sat.to_dict()
                obj["alt_km"] = round(alt, 1)
                obj["object_type"] = RiskService.detect_object_type(sat.name)
                filtered.append(obj)
        return filtered

    # -- Persistence ----------------------------------------------------------

    # -- Assessment CRUD -------------------------------------------------------

    async def list_assessments(
        self, user_id: Any, *, limit: int = 20, offset: int = 0
    ) -> tuple[list[dict[str, Any]], int]:
        """List past risk assessments for a user. Returns (items, total)."""
        count_q = (
            select(func.count())
            .select_from(RiskAssessment)
            .where(RiskAssessment.user_id == user_id)
        )
        total = (await self._db.execute(count_q)).scalar() or 0

        q = (
            select(RiskAssessment)
            .where(RiskAssessment.user_id == user_id)
            .order_by(RiskAssessment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._db.execute(q)).scalars().all()

        items = [
            {
                "id": str(row.id),
                "launch_site": row.launch_site,
                "target_orbit": row.target_orbit,
                "overall_score": row.overall_score,
                "risk_level": row.risk_level,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
        return items, total

    async def get_assessment(self, assessment_id: str, user_id: Any) -> dict[str, Any]:
        """Get a specific past assessment by ID."""
        from backend.modules.launch_risk.schemas import RecommendationSchema

        try:
            uid = uuid_mod.UUID(assessment_id)
        except ValueError as exc:
            from backend.core.exceptions import NotFoundError

            raise NotFoundError("Invalid assessment ID") from exc

        q = select(RiskAssessment).where(
            RiskAssessment.id == uid, RiskAssessment.user_id == user_id
        )
        row = (await self._db.execute(q)).scalar_one_or_none()
        if row is None:
            from backend.core.exceptions import NotFoundError

            raise NotFoundError("Assessment not found")

        recs = row.recommendations or []
        structured_recs = []
        for r in recs:
            if isinstance(r, dict) and "key" in r:
                structured_recs.append(RecommendationSchema(**r).model_dump())
            else:
                structured_recs.append(
                    {"key": "legacy", "text": str(r), "urgency": "nominal", "type": "general"}
                )

        # Normalize high_risk_objects: historical data may use "object_name" instead of "name"
        raw_hro = row.high_risk_objects or []
        normalized_hro = []
        for obj in raw_hro:
            if isinstance(obj, dict) and "object_name" in obj and "name" not in obj:
                obj = {**obj, "name": obj.pop("object_name")}
            normalized_hro.append(obj)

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
            "high_risk_objects": normalized_hro,
            "recommendations": structured_recs,
            "optimal_windows": row.optimal_windows,
            "density_analysis": row.density_analysis,
            "data_warnings": [],
        }

    async def delete_assessment(self, assessment_id: str, user_id: Any) -> None:
        """Delete a past assessment."""
        from backend.core.exceptions import NotFoundError

        try:
            uid = uuid_mod.UUID(assessment_id)
        except ValueError as exc:
            raise NotFoundError("Invalid assessment ID") from exc

        q = sql_delete(RiskAssessment).where(
            RiskAssessment.id == uid, RiskAssessment.user_id == user_id
        )
        result = await self._db.execute(q)
        await self._db.commit()
        if result.rowcount == 0:  # type: ignore[attr-defined]  # SQLAlchemy CursorResult always has rowcount
            raise NotFoundError("Assessment not found")

    # -- SpaceTrack wrappers ---------------------------------------------------

    def get_spacetrack_status(self) -> dict[str, Any]:
        """Check SpaceTrack API availability."""
        try:
            client = SpaceTrackClient(cache=self._cache)
            return {"available": client.is_configured()}
        except Exception:
            return {"available": False}

    async def get_spacetrack_objects(self, *, limit: int = 200) -> dict[str, Any]:
        """Fetch tracked objects from SpaceTrack."""
        client = SpaceTrackClient(cache=self._cache)
        if not client.is_configured():
            raise ServiceUnavailableError("SpaceTrack API not configured")
        try:
            objects = await client.fetch_all_objects(limit_per_type=limit)
        except Exception as exc:
            logger.error("Failed to fetch SpaceTrack objects: %s", exc)
            raise ServiceUnavailableError("SpaceTrack service unavailable") from exc
        return {"count": len(objects), "objects": [o.to_dict() for o in objects]}

    # -- TLE / data sources ----------------------------------------------------

    async def load_formulas(self, module: str = "launch_risk") -> None:
        """Load formula coefficients into this service instance."""
        provider = FormulaProvider(db=self._db)
        await provider.load(module)
        self._formulas = provider

    @property
    def formulas(self) -> FormulaProvider | None:
        return self._formulas

    async def get_tle_by_category(self, category: str, limit: int) -> dict[str, Any]:
        """Fetch TLE satellite data for a category via Celestrak."""
        try:
            satellites = await fetch_tle(self._cache, category=category, limit=limit)
        except Exception as exc:
            logger.error("Failed to fetch TLE data for %s: %s", category, exc)
            raise ServiceUnavailableError("TLE data temporarily unavailable") from exc
        return {
            "category": category,
            "count": len(satellites),
            "satellites": [s.to_dict() for s in satellites],
        }

    def get_data_sources_status(self) -> dict[str, dict[str, Any]]:
        """Status of all external data sources."""
        celestrak_info: dict[str, Any] = {
            "available": True,
            "categories": len(TLE_CATEGORIES),
        }
        try:
            client = SpaceTrackClient(cache=self._cache)
            spacetrack_info: dict[str, Any] = {"available": client.is_configured()}
        except Exception:
            spacetrack_info = {"available": False}
        return {"celestrak": celestrak_info, "spacetrack": spacetrack_info}

    # -- Persistence ----------------------------------------------------------

    async def save_assessment(
        self,
        *,
        result: dict[str, Any],
        user_id: Any,
        launch_site: str,
        target_orbit: str,
        launch_datetime: str | None = None,
    ) -> RiskAssessment:
        """Persist a risk assessment result to DB."""
        ra = RiskAssessment(
            user_id=user_id,
            launch_site=launch_site,
            target_orbit=target_orbit,
            launch_datetime=launch_datetime,
            overall_score=result["overall_risk_score"],
            risk_level=result["risk_level"],
            success_probability=result["success_probability"],
            collision_probability=result["collision_probability"],
            conjunction_events=result["conjunction_events"],
            risk_factors=result["risk_factors"],
            high_risk_objects=result.get("high_risk_objects", []),
            recommendations=result["recommendations"],
            optimal_windows=result.get("optimal_windows", []),
            density_analysis=result.get("density_analysis", {}),
        )
        self._db.add(ra)
        await self._db.commit()
        await self._db.refresh(ra)
        return ra


# -- Helpers ------------------------------------------------------------------


def _safe_float(value: Any, default: float = 0.0) -> float:
    """Safely convert a value to float, handling None/NaN/inf."""
    if value is None:
        return default
    try:
        f = float(value)
        return default if math.isnan(f) or math.isinf(f) else f
    except (ValueError, TypeError):
        return default
