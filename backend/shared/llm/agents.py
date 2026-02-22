"""LLM agent functions -- ADQL generation, synthesis, anomaly, intent."""

from __future__ import annotations

import logging
import re
from html import escape as html_escape
from typing import Any

from backend.shared.llm.client import LLMClient, extract_code_block, extract_json
from backend.shared.llm.prompts import (
    SYSTEM_PROMPT_ADQL,
    SYSTEM_PROMPT_ANOMALY,
    SYSTEM_PROMPT_INTENT,
    SYSTEM_PROMPT_SYNTHESIS,
)

logger = logging.getLogger(__name__)


async def natural_language_to_adql(
    client: LLMClient,
    query: str,
    context: dict | None = None,
) -> str | None:
    user_message = "<user_query>" + html_escape(query) + "</user_query>"
    if context:
        ra = context.get("ra")
        dec = context.get("dec")
        if ra is not None and dec is not None:
            ra_f = float(ra)
            dec_f = float(dec)
            if not (0 <= ra_f <= 360):
                raise ValueError(f"RA must be between 0 and 360, got {ra_f}")
            if not (-90 <= dec_f <= 90):
                raise ValueError(f"Dec must be between -90 and 90, got {dec_f}")
            user_message += f"\n\nCoordonnees de reference : RA={ra_f}, Dec={dec_f}"
        radius = context.get("radius")
        if radius is not None:
            radius_f = float(radius)
            user_message += f", rayon={radius_f} degres"

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_ADQL},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
        max_tokens=1000,
    )

    if result:
        return extract_code_block(result)
    return None


async def synthesize_results(
    client: LLMClient,
    query: str,
    data_summary: dict[str, Any],
    anomalies: dict[str, Any] | None = None,
) -> str:
    if not client.is_available:
        return "LLM non configure. Voir les donnees brutes ci-dessus."

    context_parts = [
        f"Question originale : {html_escape(query)}",
        "\nResume des donnees :",
        f"- Nombre de sources : {html_escape(str(data_summary.get('total_sources', 'N/A')))}",
    ]

    if "magnitude_range" in data_summary:
        context_parts.append(
            f"- Plage de magnitude G : {html_escape(str(data_summary['magnitude_range']))}",
        )

    if "parallax_range" in data_summary:
        context_parts.append(
            f"- Plage de parallaxe : {html_escape(str(data_summary['parallax_range']))}"
        )

    if anomalies:
        context_parts.extend(
            [
                "\nAnalyse des anomalies :",
                f"- Sources avec anomalies : {anomalies.get('sources_with_anomalies', 0)} ({anomalies.get('anomaly_rate', 0):.1f}%)",
                f"- Par type : {anomalies.get('by_type', {})}",
                f"- Par severite : {anomalies.get('by_severity', {})}",
            ]
        )

        if anomalies.get("top_anomalies"):
            context_parts.append("\nTop 3 anomalies :")
            for i, anom in enumerate(anomalies["top_anomalies"][:3], 1):
                context_parts.append(
                    f"  {i}. Source {anom['source_id']} (score: {anom['score']:.0f})",
                )
                context_parts.extend([f"     - {a['description']}" for a in anom["anomalies"][:2]])

    context = "\n".join(context_parts)

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_SYNTHESIS},
            {
                "role": "user",
                "content": f"Analyse ces resultats et produis une synthese utile :\n\n{context}",
            },
        ],
        temperature=0.3,
    )

    return result or "Erreur lors de la synthese"


async def interpret_anomaly(client: LLMClient, anomaly: dict[str, Any]) -> str:
    if not client.is_available:
        return "LLM non configure."

    known_keys = {"type", "severity", "sigma", "description", "source_id"}

    anom_type = html_escape(str(anomaly.get("type", "Anomalie")))
    severity = html_escape(str(anomaly.get("severity", "?")))
    sigma_val = anomaly.get("sigma", 0)
    sigma_str = f"{sigma_val:.1f}" if isinstance(sigma_val, (int, float)) else "?"
    description = html_escape(str(anomaly.get("description", "")))
    source_id = html_escape(str(anomaly.get("source_id", "inconnu")))

    details = {k: v for k, v in anomaly.items() if k not in known_keys}

    prompt_parts = [
        f"Type: {anom_type} | Severite: {severity} | Sigma: {sigma_str}\u03c3 | Source: {source_id}",
        f"Description: {description}",
    ]

    if details:
        detail_str = ", ".join(
            f"{html_escape(str(k))}={html_escape(str(v))}" for k, v in list(details.items())[:20]
        )
        prompt_parts.append(f"Donnees: {detail_str}")

    prompt_parts.append("\nDonne ton interpretation structuree en francais :")
    prompt = "\n".join(prompt_parts)

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_ANOMALY},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1200,
    )

    return result or "Erreur lors de l'interpretation"


async def parse_user_intent(client: LLMClient, query: str) -> dict[str, Any]:
    if not client.is_available:
        return _basic_intent_parsing(query)

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_INTENT},
            {"role": "user", "content": "<user_query>" + html_escape(query) + "</user_query>"},
        ],
        temperature=0,
    )

    if result:
        parsed = extract_json(result)
        if parsed:
            return parsed

    logger.warning("LLM intent parsing failed, falling back to regex")
    return _basic_intent_parsing(query)


def _basic_intent_parsing(query: str) -> dict[str, Any]:
    """Regex fallback when LLM unavailable or fails."""
    query_lower = query.lower()

    result: dict[str, Any] = {
        "intent": "custom",
        "object_name": None,
        "ra": None,
        "dec": None,
        "radius_deg": None,
        "catalogs": ["gaia"],
    }

    obj_match = re.search(r"\b(M\s?\d+|NGC\s?\d+|IC\s?\d+)\b", query, re.IGNORECASE)
    if obj_match:
        result["intent"] = "search_object"
        result["object_name"] = obj_match.group(1).replace(" ", "")

    ra_match = re.search(r"ra\s*[=:]\s*([\d.]+)", query_lower)
    dec_match = re.search(r"dec\s*[=:]\s*([+-]?[\d.]+)", query_lower)
    if ra_match and dec_match:
        result["intent"] = "search_region"
        result["ra"] = float(ra_match.group(1))
        result["dec"] = float(dec_match.group(1))

    radius_match = re.search(r"rayon?\s*[=:]\s*([\d.]+)", query_lower)
    if radius_match:
        result["radius_deg"] = float(radius_match.group(1))

    if "2mass" in query_lower:
        result["catalogs"].append("2mass")
    if "sdss" in query_lower:
        result["catalogs"].append("sdss")
    if "crossmatch" in query_lower or "cross-match" in query_lower:
        result["intent"] = "crossmatch"

    return result
