"""RiskService -- launch risk assessment with 5-factor model.

Ported from App-RefactorV3/src/services/launch/risk_calculator.py.
Key correction: collision probability scoring uses log-scale (NASA CARA).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

import numpy as np

from backend.modules.launch_risk.models import RiskAssessment

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


# -- Internal dataclass -------------------------------------------------------


@dataclass
class _RiskFactors:
    """Breakdown of risk factors (each 0-max_points)."""

    debris_density: float = 0.0      # 0-25
    collision_probability: float = 0.0  # 0-30
    conjunction_events: float = 0.0  # 0-20
    orbital_congestion: float = 0.0  # 0-15
    temporal: float = 0.0            # 0-10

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


class RiskService:
    """Launch risk assessment service."""

    def __init__(self, db: AsyncSession, cache: RedisCache) -> None:
        self._db = db
        self._cache = cache

    # -- Risk level -----------------------------------------------------------

    @staticmethod
    def get_risk_level(score: float) -> str:
        """Determine risk level from score."""
        if score < 20:
            return "Low"
        if score < 40:
            return "Medium"
        if score < 60:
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
        target_alt = (
            target_orbit.get("alt_min", 400) + target_orbit.get("alt_max", 450)
        ) / 2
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

            trajectory.append({
                "phase": "ascent",
                "time_seconds": int(t * 600),
                "lat": lat + delta_lat,
                "lon": lon + delta_lon,
                "alt_km": alt,
            })

        return trajectory

    # -- Collision probability ------------------------------------------------

    @staticmethod
    def calculate_collision_probability(
        launch_site: dict[str, Any],
        target_orbit: dict[str, Any],
        space_objects: list[dict[str, Any]],
        threshold_km: float = 20.0,
    ) -> tuple[float, list[dict[str, Any]]]:
        """Calculate collision probability during launch ascent (vectorized)."""
        if not space_objects:
            return 0.001, []

        valid = [
            obj for obj in space_objects
            if obj.get("lat") is not None
            and obj.get("lon") is not None
            and obj.get("alt_km") is not None
        ]
        if not valid:
            return 0.001, []

        obj_lats = np.array([o["lat"] for o in valid])
        obj_lons = np.array([o["lon"] for o in valid])
        obj_alts = np.array([o["alt_km"] for o in valid])

        trajectory = RiskService.generate_trajectory_points(launch_site, target_orbit)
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
                close_approaches.append({
                    "object_name": valid[idx].get("name", "Unknown"),
                    "object_type": valid[idx].get("object_type", "Unknown"),
                    "norad_id": valid[idx].get("norad_id", 0),
                    "distance_km": round(dist_km, 2),
                    "object_alt_km": round(_safe_float(valid[idx].get("alt_km")), 0),
                    "trajectory_alt_km": round(_safe_float(pt["alt_km"]), 0),
                    "risk_level": risk_level,
                })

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
            prob = 0.001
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
    ) -> _RiskFactors:
        """Calculate the 5 risk factors with log-scale Pc scoring."""
        factors = _RiskFactors()

        # 1. Debris density (0-25)
        density = density_analysis.get("density_per_1000km3", 0)
        factors.debris_density = min(density * 2500, 25)

        # 2. Collision probability (0-30) -- LOG SCALE (NASA CARA correction)
        # Old (linear): min(prob * 0.3, 30)
        # New (log): -log10(max(prob, 1e-10)) * k, capped at 30
        # k=10, aligned with NASA CARA thresholds (1e-7=attention, 1e-4=maneuver)
        clamped_prob = max(collision_prob, 1e-10)
        factors.collision_probability = min(-math.log10(clamped_prob) * 10, 30)
        # Invert so higher prob = higher score: 30 - log_score
        # -log10(1e-10) = 10 -> 10*10 = 100 -> capped 30 (very low prob = low score)
        # -log10(0.1) = 1 -> 10 (high prob = higher score)
        # Actually: -log10(high_prob) gives LOW value -> need to invert
        # Score = max(0, 30 - (-log10(prob) * k_inv))  or direct mapping
        # Simpler: higher prob -> lower -log10 -> we want higher score
        # So: score = min(max(0, 30 + log10(clamped_prob) * 3), 30)
        log_val = math.log10(clamped_prob)  # negative for prob < 1
        factors.collision_probability = min(max(0, 30 + log_val * 3), 30)

        # 3. Conjunction events (0-20)
        factors.conjunction_events = min(len(close_approaches) * 2, 20)

        # 4. Orbital congestion (0-15)
        total_objects = density_analysis.get("total_objects", 0)
        factors.orbital_congestion = min(total_objects / 10, 15)

        # 5. Temporal factor (0-10) -- heuristic
        if 6 <= launch_hour <= 18:
            factors.temporal = 6
        else:
            factors.temporal = 3

        return factors

    # -- Recommendations ------------------------------------------------------

    @staticmethod
    def generate_recommendations(
        risk_factors: _RiskFactors,
        density_analysis: dict[str, Any],
        close_approaches: list[dict[str, Any]],
        overall_score: float,
    ) -> list[str]:
        """Generate safety recommendations based on analysis."""
        recommendations: list[str] = []

        if risk_factors.debris_density > 15:
            recommendations.append("Consider altitude adjustment to reduce debris exposure")

        if len(close_approaches) > 5:
            recommendations.append(
                f"Monitor {len(close_approaches)} tracked objects with close approach potential"
            )

        if risk_factors.collision_probability > 10:
            recommendations.append(
                "Recommend detailed conjunction assessment with 18 SDS data"
            )

        debris_count = density_analysis.get("debris_count", 0)
        if debris_count > 50:
            recommendations.append(
                "High debris population in target orbit - consider collision avoidance maneuver capability"
            )

        if overall_score < 20:
            recommendations.append(
                "Launch conditions nominal - proceed with standard protocols"
            )
        elif overall_score < 40:
            recommendations.append(
                "Elevated awareness recommended - monitor conjunction warnings"
            )
        elif overall_score < 60:
            recommendations.append("Consider launch window optimization to reduce risk")
        else:
            recommendations.append(
                "High risk conditions - recommend launch delay for detailed analysis"
            )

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

        base_dt = datetime.now(timezone.utc).replace(
            hour=base_hour, minute=0, second=0, microsecond=0
        )
        num_windows = hours_ahead // interval_hours
        windows: list[dict[str, Any]] = []

        for i in range(num_windows):
            window_dt = base_dt + timedelta(hours=i * interval_hours)
            window_hour = window_dt.hour
            day_offset = i * interval_hours // 24

            hour_factor = 1.1 if 6 <= window_hour <= 18 else 0.9
            day_factor = 1.0 + (day_offset * 0.02)
            variation = 0.15 * math.sin(i * 0.5)
            window_risk = max(0, min(
                overall_risk * hour_factor * day_factor * (1 + variation), 100
            ))

            if window_risk < overall_risk * 0.85:
                rec = "optimal"
            elif window_risk < overall_risk:
                rec = "preferred"
            elif window_risk < overall_risk * 1.15:
                rec = "acceptable"
            else:
                rec = "elevated"

            label = "Today" if day_offset == 0 else "Tomorrow" if day_offset == 1 else f"Day {day_offset + 1}"

            windows.append({
                "window_datetime": window_dt.isoformat(),
                "window_hour_utc": window_hour,
                "day_offset": day_offset,
                "day_label": label,
                "hours_from_now": i * interval_hours,
                "risk_score": round(window_risk, 1),
                "risk_level": RiskService.get_risk_level(window_risk),
                "recommendation": rec,
            })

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
    ) -> dict[str, Any]:
        """Perform comprehensive launch risk assessment."""
        alt_min = target_orbit.get("alt_min", 350)
        alt_max = target_orbit.get("alt_max", 450)

        density_analysis = RiskService.calculate_orbital_density(
            space_objects, alt_min, alt_max
        )

        collision_prob, close_approaches = RiskService.calculate_collision_probability(
            launch_site, target_orbit, space_objects, threshold_km=20.0
        )

        launch_hour = launch_datetime.hour if launch_datetime else 12
        risk_factors = RiskService.calculate_risk_factors(
            density_analysis, collision_prob, close_approaches, launch_hour
        )

        overall_risk = min(max(risk_factors.total, 0), 100)
        risk_level = RiskService.get_risk_level(overall_risk)

        base_success = 100 - overall_risk
        success_probability = max(min(base_success * 0.98, 99.5), 50)

        recommendations = RiskService.generate_recommendations(
            risk_factors, density_analysis, close_approaches, overall_risk
        )

        optimal_windows = RiskService.generate_optimal_windows(
            launch_hour, overall_risk, hours_ahead=72, interval_hours=4
        )

        return {
            "overall_risk_score": round(overall_risk, 1),
            "risk_level": risk_level,
            "success_probability": round(success_probability, 1),
            "collision_probability": round(collision_prob, 4),
            "conjunction_events": len(close_approaches),
            "risk_factors": risk_factors.to_dict(),
            "high_risk_objects": close_approaches[:10],
            "recommendations": recommendations,
            "optimal_windows": optimal_windows,
            "density_analysis": density_analysis,
        }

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
