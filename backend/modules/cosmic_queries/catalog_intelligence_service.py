"""CatalogIntelligenceService -- LLM interpretation and anomaly detection."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from backend.core.exceptions import ServiceUnavailableError
from backend.shared.llm.agents import interpret_anomaly as llm_interpret_anomaly
from backend.shared.llm.agents import parse_user_intent

if TYPE_CHECKING:
    from backend.shared.anomaly import AnomalyService
    from backend.shared.data_sources.vizier import VizierSource
    from backend.shared.llm.client import LLMClient

AnomalyServiceFactory = Callable[[], Awaitable["AnomalyService"]]

logger = logging.getLogger(__name__)


class CatalogIntelligenceService:
    """Sub-service for LLM interpretation and anomaly detection."""

    def __init__(
        self,
        llm: LLMClient | None,
        anomaly_factory: AnomalyServiceFactory | None,
        vizier: VizierSource,
    ) -> None:
        self._llm = llm
        self._anomaly_factory = anomaly_factory
        self._vizier = vizier

    # -- Natural language interpretation ----------------------------------------

    async def interpret_query(
        self,
        query: str,
        _context: dict[str, Any] | None = None,
        *,
        resolve_object: Callable[[str], Awaitable[dict[str, Any] | None]],
        lang: str = "en",
    ) -> dict[str, Any]:
        """Parse a natural-language query into structured search parameters."""
        if self._llm is None:
            from backend.shared.llm.agents import basic_intent_parsing

            intent_data = basic_intent_parsing(query, lang=lang)
        else:
            intent_data = await parse_user_intent(self._llm, query, lang=lang)

        result: dict[str, Any] = {
            "success": True,
            "intent": intent_data.get("intent"),
            "object_name": intent_data.get("object_name"),
            "ra": intent_data.get("ra"),
            "dec": intent_data.get("dec"),
            "radius_deg": intent_data.get("radius_deg"),
            "catalogs": intent_data.get("catalogs"),
            "resolved_coords": None,
            "adql": intent_data.get("adql"),
            "error": None,
        }

        # If an object was identified, resolve its coordinates via SIMBAD
        if result["intent"] == "search_object" and result["object_name"]:
            try:
                resolved = await resolve_object(result["object_name"])
                if resolved:
                    result["resolved_coords"] = {
                        "ra": resolved["ra"],
                        "dec": resolved["dec"],
                    }
                    result["ra"] = resolved["ra"]
                    result["dec"] = resolved["dec"]
                else:
                    result["error"] = f"Could not resolve object: {result['object_name']}"
            except (OSError, ValueError) as e:
                logger.warning(
                    "Object resolution failed for %s: %s", result["object_name"], e, exc_info=True
                )
                result["error"] = f"Resolution failed: {e}"

        return result

    # -- LLM -------------------------------------------------------------------

    async def get_llm_status(self) -> dict[str, Any]:
        if self._llm is None:
            return {
                "available": False,
                "error": "No LLM configured.",
            }
        return await self._llm.get_status()

    async def interpret_anomaly(
        self, anomaly: dict[str, Any], *, lang: str = "en"
    ) -> dict[str, Any]:
        if self._llm is None or not self._llm.is_available:
            return {
                "success": False,
                "error": "LLM not available",
            }
        try:
            result = await llm_interpret_anomaly(self._llm, anomaly, lang=lang)
            if not result or not result.strip():
                return {"success": False, "error": "LLM returned empty interpretation"}
            return {"success": True, "interpretation": result}
        except (OSError, ValueError, RuntimeError) as e:
            logger.exception("LLM interpretation failed: %s", e)
            return {"success": False, "error": "LLM interpretation failed"}

    # -- Anomaly detection -----------------------------------------------------

    async def detect_anomalies(
        self,
        data: list[dict[str, Any]],
        *,
        sigma_threshold: float = 3.0,
        detect_photometric: bool = True,
        detect_astrometric: bool = True,
        detect_color: bool = True,
        detect_missing: bool = True,
    ) -> dict[str, Any]:
        """Delegate anomaly detection to AnomalyService."""
        if self._anomaly_factory is None:
            raise ServiceUnavailableError("AnomalyService factory not configured")
        svc = await self._anomaly_factory()
        return svc.analyze_crossmatch_data(
            data,
            sigma_threshold=sigma_threshold,
            detect_photometric=detect_photometric,
            detect_astrometric=detect_astrometric,
            detect_color=detect_color,
            detect_missing=detect_missing,
        )
