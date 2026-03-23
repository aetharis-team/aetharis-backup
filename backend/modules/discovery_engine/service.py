"""DiscoveryService -- orchestrates scan and interpretation pipelines."""

from __future__ import annotations

import logging
import math
import uuid
from typing import TYPE_CHECKING, Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import (
    NotFoundError,
    ServiceUnavailableError,
    ValidationError,
)
from backend.modules.discovery_engine.models import DiscoveryRule as RuleModel
from backend.modules.discovery_engine.poi_service import POIService, poi_to_response
from backend.modules.discovery_engine.rule_repository import RuleRepository
from backend.modules.discovery_engine.rules_service import RulesService, get_preset_rules
from backend.shared.anomaly_service import AnomalyService
from backend.shared.data_sources.vizier import SimbadError
from backend.shared.formula_provider import FormulaProvider

if TYPE_CHECKING:
    import pandas as pd
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.discovery_engine.schemas import BatchPOIItem
    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.vizier import VizierSource
    from backend.shared.llm.client import LLMClient

logger = logging.getLogger(__name__)


class DiscoveryService:
    """Orchestrates scan_region and interpret_poi pipelines.

    Extracts business logic from the router so endpoints remain thin adapters.
    """

    def __init__(
        self,
        db: AsyncSession,
        cache: RedisCache,
        vizier: VizierSource,
        llm: LLMClient | None = None,
    ) -> None:
        self._db = db
        self._cache = cache
        self._vizier = vizier
        self._llm = llm
        self._poi_svc = POIService(db)
        self._rule_repo = RuleRepository(db)

    # -- Scan pipeline ---------------------------------------------------------

    async def scan_region(
        self,
        *,
        ra: float | None,
        dec: float | None,
        radius_deg: float,
        target: str | None,
        user_id: uuid.UUID,
    ) -> dict[str, Any]:
        """Execute the full scan pipeline: resolve -> query -> anomalies -> rules -> persist."""
        import pandas as pd_mod

        ra, dec = await self._resolve_coordinates(ra, dec, target)

        gaia_data = await self._query_gaia(ra, dec, radius_deg)
        if not gaia_data:
            return {"sources_scanned": 0, "anomalies_found": 0, "pois_found": 0, "pois": []}

        data = [self._sanitize_row(row) for row in gaia_data]

        provider = FormulaProvider(db=self._db)
        await provider.load("discovery_engine")

        anomaly_result = self._detect_anomalies(data, provider)
        source_anomalies = anomaly_result.get("source_anomalies", {})
        anomalies_by_source: dict[str, list[dict[str, Any]]] = {
            sid: info.get("anomalies", []) for sid, info in source_anomalies.items()
        }

        df = pd_mod.DataFrame(data)
        poi_results = self._evaluate_rules(df, anomalies_by_source, provider)

        created_pois = await self._persist_pois(poi_results, user_id, target)

        return {
            "sources_scanned": len(data),
            "anomalies_found": anomaly_result.get("total_anomalies", 0),
            "pois_found": len(created_pois),
            "pois": [poi_to_response(p) for p in created_pois],
        }

    async def _resolve_coordinates(
        self, ra: float | None, dec: float | None, target: str | None
    ) -> tuple[float, float]:
        if target and (ra is None or dec is None):
            try:
                resolved = await self._vizier.resolve_object_name(target)
            except SimbadError as exc:
                raise ServiceUnavailableError(f"SIMBAD service unavailable: {exc}") from exc
            except Exception as exc:
                logger.error("Unexpected error resolving '%s': %s", target, exc, exc_info=True)
                raise ServiceUnavailableError("Name resolution temporarily unavailable") from exc
            if resolved is None:
                raise NotFoundError(f"Object '{target}' not found")
            ra = resolved["ra"]
            dec = resolved["dec"]
        if ra is None or dec is None:
            raise ValidationError("Coordinates or target name required")
        return ra, dec

    async def _query_gaia(self, ra: float, dec: float, radius_deg: float) -> list[dict[str, Any]]:
        try:
            gaia_result = await self._vizier.query_catalog(
                "gaia", ra=ra, dec=dec, radius_deg=radius_deg, limit=500
            )
        except Exception as exc:
            logger.error("Gaia catalog query failed: %s", exc)
            raise ServiceUnavailableError("Catalog query temporarily unavailable") from exc
        return gaia_result.to_dict(orient="records") if not gaia_result.empty else []

    @staticmethod
    def _sanitize_row(row: dict[str, Any]) -> dict[str, Any]:
        def _sanitize(val: Any) -> Any:
            if isinstance(val, np.integer):
                return int(val)
            if isinstance(val, (float, np.floating)):
                return None if math.isnan(val) else float(val)
            if isinstance(val, np.ndarray):
                return val.tolist()
            return val

        return {k: _sanitize(v) for k, v in row.items()}

    @staticmethod
    def _detect_anomalies(data: list[dict[str, Any]], provider: FormulaProvider) -> dict[str, Any]:
        anomaly_svc = AnomalyService(formulas=provider)
        try:
            return anomaly_svc.analyze_crossmatch_data(data)
        except Exception as exc:
            logger.warning("Anomaly detection failed, continuing without anomalies: %s", exc)
            return {"source_anomalies": {}, "total_anomalies": 0}

    @staticmethod
    def _evaluate_rules(
        df: pd.DataFrame,
        anomalies_by_source: dict[str, list[dict[str, Any]]],
        provider: FormulaProvider,
    ) -> list[Any]:
        rules_svc = RulesService(formulas=provider)
        return rules_svc.evaluate_dataframe(df, anomalies_by_source)

    async def _persist_pois(
        self, poi_results: list[Any], user_id: uuid.UUID, region: str | None
    ) -> list[Any]:
        created: list[Any] = []
        rule_cache: dict[str, Any] = {}
        for pr in poi_results:
            try:
                if pr.rule_name in rule_cache:
                    db_rule = rule_cache[pr.rule_name]
                else:
                    db_rule = await self._ensure_rule_in_db(pr.rule_id, pr.rule_name, user_id)
                    rule_cache[pr.rule_name] = db_rule
            except Exception as exc:
                logger.error("Failed to ensure rule %s in DB: %s", pr.rule_id, exc, exc_info=True)
                await self._db.rollback()
                continue
            try:
                poi = await self._poi_svc.create_poi(
                    user_id=user_id,
                    source_id=pr.source_id,
                    rule_id=db_rule.id,
                    rule_name=pr.rule_name,
                    score=pr.score,
                    ra=pr.ra,
                    dec=pr.dec,
                    source_data=pr.source_data,
                    anomalies=pr.anomalies,
                    region=region,
                )
                created.append(poi)
            except IntegrityError:
                await self._db.rollback()
                logger.debug("Skipping duplicate POI %s", pr.source_id)
            except Exception:
                await self._db.rollback()
                logger.error("Failed to create POI %s: %s", pr.source_id, pr, exc_info=True)
        return created

    async def batch_create_pois(
        self,
        *,
        items: list[BatchPOIItem],
        user_id: uuid.UUID,
    ) -> dict[str, Any]:
        """Create POIs from batch input, resolving rule IDs heuristically.

        Short rule_id strings are treated as preset identifiers and looked up
        via _ensure_rule_in_db.  Longer strings are parsed as UUIDs; if parsing
        fails the preset path is used as a fallback.
        """
        created = 0
        failed = 0
        errors: list[str] = []
        for item in items:
            try:
                rule_id = uuid.UUID(item.rule_id) if len(item.rule_id) > 10 else None
            except (ValueError, AttributeError):
                rule_id = None

            if rule_id is None:
                db_rule = await self._ensure_rule_in_db(item.rule_id, item.rule_name, user_id)
                rule_id = db_rule.id
            else:
                rule = await self._rule_repo.get_rule(rule_id)
                if rule is None:
                    msg = f"Rule {rule_id} not found for source {item.source_id}"
                    logger.warning(msg)
                    errors.append(msg)
                    failed += 1
                    continue
                if rule.user_id is not None and rule.user_id != user_id:
                    msg = f"Not allowed to use rule {rule_id} for source {item.source_id}"
                    logger.warning(msg)
                    errors.append(msg)
                    failed += 1
                    continue

            try:
                await self._poi_svc.create_poi(
                    user_id=user_id,
                    source_id=item.source_id,
                    rule_id=rule_id,
                    rule_name=item.rule_name,
                    score=item.score,
                    ra=item.ra,
                    dec=item.dec,
                    source_data=item.source_data,
                    anomalies=item.anomalies,
                )
                created += 1
            except Exception:
                await self._db.rollback()
                logger.error("Failed to create POI %s: %s", item.source_id, item, exc_info=True)
                errors.append(f"Failed to create POI {item.source_id}")
                failed += 1

        return {"success": True, "created": created, "failed": failed, "errors": errors}

    async def _ensure_rule_in_db(self, preset_id: str, rule_name: str, _user_id: uuid.UUID) -> Any:
        result = await self._db.execute(
            select(RuleModel)
            .where(RuleModel.name == rule_name, RuleModel.user_id.is_(None))
            .limit(1)
        )
        existing = result.scalar_one_or_none()
        if existing:
            return existing

        presets = get_preset_rules()
        preset = next((p for p in presets if p.id == preset_id), None)
        if preset is None:
            raise NotFoundError(f"Preset {preset_id} not found")
        conditions = [
            {"field": c.field, "operator": c.operator, "value": c.value} for c in preset.conditions
        ]
        try:
            return await self._rule_repo.save_rule(
                name=rule_name,
                conditions=conditions,
                priority=preset.priority.value,
                tags=preset.tags,
                is_preset=True,
            )
        except IntegrityError:
            await self._db.rollback()
            result = await self._db.execute(
                select(RuleModel).where(RuleModel.name == rule_name).limit(1)
            )
            return result.scalar_one()

    # -- Interpret pipeline ----------------------------------------------------

    async def interpret_poi(self, poi_id: uuid.UUID, user_id: uuid.UUID) -> dict[str, Any]:
        """Generate LLM interpretation for a POI."""
        poi = await self._poi_svc.get_poi(poi_id)
        if not poi or poi.user_id != user_id:
            raise NotFoundError("POI not found")

        if not self._llm or not self._llm.is_available:
            return {"success": False, "error": "LLM service unavailable"}

        try:
            from backend.shared.llm.agents import interpret_anomaly

            anomaly_data = {
                "source_id": poi.source_id,
                "rule_name": poi.rule_name,
                "score": poi.score,
                "ra": poi.ra,
                "dec": poi.dec,
                "anomalies": poi.anomalies,
                "source_data": poi.source_data,
            }
            interpretation = await interpret_anomaly(self._llm, anomaly_data)
            await self._poi_svc.update_poi_interpretation(poi_id, interpretation)
            return {"success": True, "interpretation": interpretation}
        except Exception as exc:
            logger.warning("Interpretation failed for POI %s: %s", poi_id, exc)
            return {"success": False, "error": "Interpretation failed"}
