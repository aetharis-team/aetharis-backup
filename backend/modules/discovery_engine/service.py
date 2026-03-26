"""DiscoveryService -- orchestrates scan and interpretation pipelines."""

from __future__ import annotations

import logging
import math
import uuid
from typing import TYPE_CHECKING, Any

import numpy as np
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import (
    DomainValidationError,
    NotFoundError,
    ServiceUnavailableError,
)
from backend.modules.discovery_engine.external_poi_repository import ExternalPOIRepository
from backend.modules.discovery_engine.models import POI
from backend.modules.discovery_engine.poi_repository import POIRepository
from backend.modules.discovery_engine.rule_repository import RuleRepository
from backend.modules.discovery_engine.rules_service import RulesService, get_preset_rules
from backend.modules.discovery_engine.schemas import (
    ExternalMatchResponse,
    POIListResponse,
    POIResponse,
)
from backend.shared.anomaly import AnomalyService
from backend.shared.data_sources.vizier import SimbadError
from backend.shared.formula_provider import FormulaProvider

if TYPE_CHECKING:
    import pandas as pd
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.discovery_engine.matcher_integration import DiscoveryMatcher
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
        cache: RedisCache | None = None,
        vizier: VizierSource | None = None,
        llm: LLMClient | None = None,
        matcher: DiscoveryMatcher | None = None,
    ) -> None:
        self._db = db
        self._cache = cache
        self._vizier = vizier
        self._llm = llm
        self._matcher = matcher
        self._poi_repo = POIRepository(db)
        self._ext_poi_repo = ExternalPOIRepository(db)
        self._rule_repo = RuleRepository(db)

    # -- POI response helpers ---------------------------------------------------

    @staticmethod
    def _poi_to_response(poi: Any) -> POIResponse:
        """Convert a POI ORM object to a response schema."""
        ext_matches = []
        if hasattr(poi, "external_matches") and poi.external_matches:
            for m in poi.external_matches:
                ep = m.external_poi
                props = ep.properties or {}
                ext_matches.append(
                    ExternalMatchResponse(
                        external_id=ep.external_id,
                        source=ep.source,
                        name=ep.name,
                        object_type=ep.object_type,
                        separation_arcsec=m.separation_arcsec,
                        confidence=m.confidence,
                        magnitude=ep.magnitude,
                        magnitude_band=props.get("magnitude_band"),
                        magnitude_max=props.get("magnitude_max"),
                        magnitude_min=props.get("magnitude_min"),
                        period_days=props.get("period_days"),
                        variability_type=ep.variability_type,
                    )
                )
        return POIResponse(
            id=poi.id,
            source_id=poi.source_id,
            rule_id=poi.rule_id,
            rule_name=poi.rule_name,
            status=poi.status,
            score=poi.score,
            ra=poi.ra,
            dec=poi.dec,
            source_data=poi.source_data,
            anomalies=poi.anomalies,
            interpretation=poi.interpretation,
            notes=poi.notes,
            region=poi.region,
            created_at=poi.created_at,
            updated_at=poi.updated_at,
            external_matches=ext_matches,
        )

    # -- POI CRUD (thin delegation to repository) -----------------------------

    async def list_pois(
        self,
        user_id: uuid.UUID,
        *,
        status: str | None = None,
        min_score: float | None = None,
        order_by: str = "score",
        descending: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> POIListResponse:
        """List POIs with optional filtering and sorting."""
        pois = await self._poi_repo.list_pois(
            user_id=user_id,
            status=status,
            min_score=min_score,
            order_by=order_by,
            descending=descending,
            limit=limit,
            offset=offset,
        )
        total = await self._poi_repo.count_pois(user_id=user_id, status=status, min_score=min_score)
        return POIListResponse(
            total=total,
            pois=[self._poi_to_response(p) for p in pois],
        )

    async def get_poi(self, poi_id: uuid.UUID, user_id: uuid.UUID) -> POIResponse:
        """Get a specific POI with ownership check."""
        poi = await self._verify_ownership(poi_id, user_id)
        return self._poi_to_response(poi)

    async def update_poi_status(
        self,
        poi_id: uuid.UUID,
        user_id: uuid.UUID,
        status: str,
        notes: str | None = None,
    ) -> None:
        """Update a POI's status after verifying ownership."""
        await self._verify_ownership(poi_id, user_id)
        await self._poi_repo.update_poi_status(poi_id, status, notes)

    async def delete_poi(self, poi_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Delete a POI after verifying ownership."""
        await self._verify_ownership(poi_id, user_id)
        await self._poi_repo.delete_poi(poi_id)

    async def get_stats(self, user_id: uuid.UUID) -> dict[str, Any]:
        """Get discovery statistics by aggregating POI and rule repos."""
        stats = await self._poi_repo.get_poi_stats(user_id)
        rule_stats = await self._rule_repo.get_rule_stats(user_id)
        return {**stats, "rules": rule_stats}

    async def _verify_ownership(self, poi_id: uuid.UUID, user_id: uuid.UUID) -> Any:
        """Fetch POI and verify user owns it. Raises NotFoundError if not."""
        poi = await self._poi_repo.get_poi(poi_id)
        if not poi or poi.user_id != user_id:
            raise NotFoundError("POI not found")
        return poi

    # -- Scan pipeline ---------------------------------------------------------

    async def scan_region(
        self,
        *,
        ra: float | None,
        dec: float | None,
        radius_deg: float,
        target: str | None,
        user_id: uuid.UUID,
        match_external: bool = False,
    ) -> dict[str, Any]:
        """Execute the full scan pipeline: resolve -> query -> anomalies -> rules -> persist.

        Catches unexpected exceptions and wraps them in ServiceUnavailableError
        with a capped message to avoid leaking internals to the client.
        """
        try:
            return await self._scan_region_pipeline(
                ra=ra,
                dec=dec,
                radius_deg=radius_deg,
                target=target,
                user_id=user_id,
                match_external=match_external,
            )
        except (NotFoundError, ServiceUnavailableError, DomainValidationError):
            raise
        except Exception as exc:
            logger.error("Scan failed: %s", exc, exc_info=True)
            raise ServiceUnavailableError("Scan region temporarily unavailable") from exc

    async def _scan_region_pipeline(
        self,
        *,
        ra: float | None,
        dec: float | None,
        radius_deg: float,
        target: str | None,
        user_id: uuid.UUID,
        match_external: bool = False,
    ) -> dict[str, Any]:
        """Inner pipeline for scan_region -- no error wrapping."""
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

        if match_external and self._matcher and created_pois:
            await self._run_external_matching(created_pois, user_id)

        provenance = await self._get_scan_provenance(ra, dec, radius_deg)

        return {
            "sources_scanned": len(data),
            "anomalies_found": anomaly_result.get("total_anomalies", 0),
            "pois_found": len(created_pois),
            "pois": [self._poi_to_response(p) for p in created_pois],
            "provenance": provenance,
        }

    async def _run_external_matching(self, pois: list[Any], user_id: uuid.UUID) -> None:
        """Best-effort external catalog matching and persistence.

        Silently catches all exceptions so that a matching failure never
        breaks the scan pipeline.
        """
        try:
            match_results = await self._matcher.match_pois_batch(pois)  # type: ignore[union-attr]  # guarded by if self._matcher in caller
            pois_by_source_id = {p.source_id: p for p in pois}
            for source_id, matches in match_results.items():
                poi = pois_by_source_id.get(source_id)
                if poi is None:
                    continue
                for m in matches:
                    extra = dict(m.extra_data) if m.extra_data else {}
                    variability_type = extra.pop("variability_type", None)
                    # Remove non-property keys from extra_data before storing as properties
                    extra.pop("external_id", None)
                    properties = extra if extra else None
                    ext_poi, _ = await self._ext_poi_repo.get_or_create_external_poi(
                        user_id=user_id,
                        external_id=m.external_id,
                        source=m.source,
                        ra=m.ra,
                        dec=m.dec,
                        name=m.name,
                        object_type=m.object_type,
                        magnitude=m.magnitude,
                        variability_type=variability_type,
                        properties=properties,
                    )
                    await self._ext_poi_repo.link_match(
                        poi_id=poi.id,
                        external_poi_id=ext_poi.id,
                        separation_arcsec=m.separation_arcsec,
                        confidence=m.confidence,
                    )
        except Exception as exc:
            logger.warning(
                "External matching failed (best-effort), scan continues: %s",
                exc,
                exc_info=True,
            )

    async def _get_scan_provenance(
        self, ra: float, dec: float, radius_deg: float
    ) -> dict[str, Any] | None:
        """Build provenance metadata for a scan by inspecting the VizieR cache."""
        if self._cache is None or self._vizier is None:
            return None

        try:
            from backend.shared.cache import CacheResult
            from backend.shared.data_sources.vizier import (
                CACHE_SOURCE as VIZIER_CACHE_SOURCE,
            )
            from backend.shared.data_sources.vizier import (
                DEFAULT_CACHE_TTL as VIZIER_CACHE_TTL,
            )
            from backend.shared.data_sources.vizier_catalogs import CATALOGS
            from backend.shared.schemas import DataProvenance

            key = self._vizier._cache_key("gaia", ra, dec, radius_deg, 500)
            result = await self._cache.get_with_provenance(
                VIZIER_CACHE_SOURCE, key, allow_stale=True, ttl=VIZIER_CACHE_TTL
            )
            if isinstance(result, CacheResult) and isinstance(result.provenance, DataProvenance):
                prov = result.provenance.model_copy(
                    update={"source": f"vizier:{CATALOGS.get('gaia', 'gaia')}"}
                )
                return prov.model_dump(mode="json")
        except (AttributeError, TypeError):
            # Graceful degradation: provenance is best-effort
            pass
        return None

    async def _resolve_coordinates(
        self, ra: float | None, dec: float | None, target: str | None
    ) -> tuple[float, float]:
        assert self._vizier is not None  # guaranteed by scan_region caller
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
            raise DomainValidationError("Coordinates or target name required")
        return ra, dec

    async def _query_gaia(self, ra: float, dec: float, radius_deg: float) -> list[dict[str, Any]]:
        assert self._vizier is not None  # guaranteed by scan_region caller
        try:
            gaia_result = await self._vizier.query_catalog(
                "gaia", ra=ra, dec=dec, radius_deg=radius_deg, limit=500
            )
        except Exception as exc:
            logger.error("Gaia catalog query failed: %s", exc, exc_info=True)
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
            logger.warning(
                "Anomaly detection failed, continuing without anomalies: %s", exc, exc_info=True
            )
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
        rule_cache: dict[str, Any] = {}
        resolved: list[tuple[Any, Any]] = []
        for pr in poi_results:
            try:
                if pr.rule_name not in rule_cache:
                    db_rule = await self._ensure_rule_in_db(pr.rule_id, pr.rule_name, user_id)
                    rule_cache[pr.rule_name] = db_rule
                resolved.append((pr, rule_cache[pr.rule_name]))
            except Exception as exc:
                logger.error("Failed to ensure rule %s in DB: %s", pr.rule_id, exc, exc_info=True)
                await self._db.rollback()

        if not resolved:
            return []

        source_ids = [pr.source_id for pr, _ in resolved]
        existing = await self._poi_repo.filter_existing_source_ids(source_ids, user_id)

        new_pois: list[POI] = []
        for pr, db_rule in resolved:
            if pr.source_id in existing:
                logger.debug("Skipping duplicate POI %s", pr.source_id)
                continue
            new_pois.append(
                POI(
                    user_id=user_id,
                    source_id=pr.source_id,
                    rule_id=db_rule.id,
                    rule_name=pr.rule_name,
                    score=pr.score,
                    ra=pr.ra,
                    dec=pr.dec,
                    source_data=pr.source_data,
                    anomalies=pr.anomalies or [],
                    region=region,
                )
            )

        try:
            return await self._poi_repo.bulk_create_pois(new_pois)
        except Exception as exc:
            await self._db.rollback()
            logger.error("Failed to bulk create %d POIs: %s", len(new_pois), exc, exc_info=True)
            return []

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

        Uses rule caching and bulk insert to avoid N+1 queries.
        """
        rule_cache: dict[str, uuid.UUID] = {}
        resolved: list[tuple[BatchPOIItem, uuid.UUID]] = []
        errors: list[str] = []
        failed = 0

        for item in items:
            try:
                rule_id_parsed = uuid.UUID(item.rule_id) if len(item.rule_id) > 10 else None
            except (ValueError, AttributeError):
                rule_id_parsed = None

            if rule_id_parsed is None:
                cache_key = f"preset:{item.rule_name}"
                if cache_key not in rule_cache:
                    db_rule = await self._ensure_rule_in_db(item.rule_id, item.rule_name, user_id)
                    rule_cache[cache_key] = db_rule.id
                resolved.append((item, rule_cache[cache_key]))
            else:
                uuid_key = str(rule_id_parsed)
                if uuid_key not in rule_cache:
                    rule = await self._rule_repo.get_rule(rule_id_parsed)
                    if rule is None:
                        msg = f"Rule {rule_id_parsed} not found for source {item.source_id}"
                        logger.warning(msg)
                        errors.append(msg)
                        failed += 1
                        continue
                    if rule.user_id is not None and rule.user_id != user_id:
                        msg = (
                            f"Not allowed to use rule {rule_id_parsed} for source {item.source_id}"
                        )
                        logger.warning(msg)
                        errors.append(msg)
                        failed += 1
                        continue
                    rule_cache[uuid_key] = rule_id_parsed
                resolved.append((item, rule_cache[uuid_key]))

        if not resolved:
            return {"success": True, "created": 0, "failed": failed, "errors": errors}

        source_ids = [item.source_id for item, _ in resolved]
        existing = await self._poi_repo.filter_existing_source_ids(source_ids, user_id)

        new_pois: list[POI] = []
        skipped = 0
        for item, rule_id in resolved:
            if item.source_id in existing:
                logger.debug("Skipping duplicate POI %s", item.source_id)
                skipped += 1
                continue
            new_pois.append(
                POI(
                    user_id=user_id,
                    source_id=item.source_id,
                    rule_id=rule_id,
                    rule_name=item.rule_name,
                    score=item.score,
                    ra=item.ra,
                    dec=item.dec,
                    source_data=item.source_data,
                    anomalies=item.anomalies or [],
                )
            )

        try:
            created_pois = await self._poi_repo.bulk_create_pois(new_pois)
        except Exception as exc:
            await self._db.rollback()
            logger.error("Failed to bulk create POIs: %s", exc, exc_info=True)
            return {
                "success": False,
                "created": 0,
                "failed": failed + skipped + len(new_pois),
                "errors": [*errors, f"Bulk insert failed: {exc}"],
            }

        return {
            "success": True,
            "created": len(created_pois),
            "failed": failed + skipped,
            "errors": errors,
        }

    async def _ensure_rule_in_db(self, preset_id: str, rule_name: str, _user_id: uuid.UUID) -> Any:
        existing = await self._rule_repo.find_preset_by_name(rule_name)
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
            found = await self._rule_repo.find_preset_by_name(rule_name)
            if found is None:
                raise  # pragma: no cover -- should not happen in practice
            return found

    # -- Interpret pipeline ----------------------------------------------------

    async def interpret_poi(self, poi_id: uuid.UUID, user_id: uuid.UUID) -> dict[str, Any]:
        """Generate LLM interpretation for a POI."""
        poi = await self._verify_ownership(poi_id, user_id)

        if not self._llm or not self._llm.is_available:
            raise ServiceUnavailableError("LLM service unavailable")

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
            await self._poi_repo.update_poi_interpretation(poi_id, interpretation)
            return {"success": True, "interpretation": interpretation}
        except ServiceUnavailableError:
            raise
        except Exception as exc:
            logger.warning("Interpretation failed for POI %s: %s", poi_id, exc, exc_info=True)
            raise ServiceUnavailableError("Interpretation failed") from exc
