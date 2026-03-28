"""LLM agent functions -- ADQL generation, synthesis, anomaly, intent."""

from __future__ import annotations

import logging
import re
from html import escape as html_escape
from typing import Any

from backend.shared.llm.client import LLMClient, extract_code_block, extract_json
from backend.shared.llm.prompts import (
    get_system_prompt_adql,
    get_system_prompt_anomaly,
    get_system_prompt_intent,
    get_system_prompt_synthesis,
)

logger = logging.getLogger(__name__)

# -- i18n labels for agent-level strings ---------------------------------------

_AGENT_LABELS: dict[str, dict[str, str]] = {
    "fr": {
        "coords_ref": "Coordonnees de reference",
        "radius_label": "rayon",
        "radius_unit": "degres",
        "original_question": "Question originale",
        "data_summary": "Resume des donnees",
        "num_sources": "Nombre de sources",
        "mag_range": "Plage de magnitude G",
        "parallax_range": "Plage de parallaxe",
        "anomaly_analysis": "Analyse des anomalies",
        "sources_with_anomalies": "Sources avec anomalies",
        "by_type": "Par type",
        "by_severity": "Par severite",
        "top_anomalies": "Top 3 anomalies",
        "analyze_instruction": "Analyse ces resultats et produis une synthese utile",
        "interpret_instruction": "Donne ton interpretation structuree en francais",
        "fallback_unavailable": "LLM non configure. Voir les donnees brutes ci-dessus.",
        "fallback_unavailable_short": "LLM non configure.",
        "fallback_error": "Erreur lors de la synthese",
        "default_anomaly_type": "Anomalie",
        "default_source": "inconnu",
    },
    "en": {
        "coords_ref": "Reference coordinates",
        "radius_label": "radius",
        "radius_unit": "degrees",
        "original_question": "Original question",
        "data_summary": "Data summary",
        "num_sources": "Number of sources",
        "mag_range": "G magnitude range",
        "parallax_range": "Parallax range",
        "anomaly_analysis": "Anomaly analysis",
        "sources_with_anomalies": "Sources with anomalies",
        "by_type": "By type",
        "by_severity": "By severity",
        "top_anomalies": "Top 3 anomalies",
        "analyze_instruction": "Analyze these results and produce a useful synthesis",
        "interpret_instruction": "Give your structured interpretation in English",
        "fallback_unavailable": "LLM not configured. See raw data above.",
        "fallback_unavailable_short": "LLM not configured.",
        "fallback_error": "Error during synthesis",
        "default_anomaly_type": "Anomaly",
        "default_source": "unknown",
    },
}

_SUPPORTED_LANGS = ("fr", "en")


def _lang_or_default(lang: str) -> str:
    return lang if lang in _SUPPORTED_LANGS else "fr"


async def natural_language_to_adql(
    client: LLMClient,
    query: str,
    context: dict | None = None,
    *,
    lang: str = "fr",
) -> str | None:
    lang = _lang_or_default(lang)
    lb = _AGENT_LABELS[lang]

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
            user_message += f"\n\n{lb['coords_ref']} : RA={ra_f}, Dec={dec_f}"
        radius = context.get("radius")
        if radius is not None:
            radius_f = float(radius)
            user_message += f", {lb['radius_label']}={radius_f} {lb['radius_unit']}"

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": get_system_prompt_adql(lang)},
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
    *,
    lang: str = "fr",
) -> str:
    lang = _lang_or_default(lang)
    lb = _AGENT_LABELS[lang]

    if not client.is_available:
        return lb["fallback_unavailable"]

    context_parts = [
        f"{lb['original_question']} : {html_escape(query)}",
        f"\n{lb['data_summary']} :",
        f"- {lb['num_sources']} : {html_escape(str(data_summary.get('total_sources', 'N/A')))}",
    ]

    if "magnitude_range" in data_summary:
        context_parts.append(
            f"- {lb['mag_range']} : {html_escape(str(data_summary['magnitude_range']))}",
        )

    if "parallax_range" in data_summary:
        context_parts.append(
            f"- {lb['parallax_range']} : {html_escape(str(data_summary['parallax_range']))}"
        )

    if anomalies:
        context_parts.extend(
            [
                f"\n{lb['anomaly_analysis']} :",
                f"- {lb['sources_with_anomalies']} : {anomalies.get('sources_with_anomalies', 0)} ({anomalies.get('anomaly_rate', 0):.1f}%)",
                f"- {lb['by_type']} : {anomalies.get('by_type', {})}",
                f"- {lb['by_severity']} : {anomalies.get('by_severity', {})}",
            ]
        )

        if anomalies.get("top_anomalies"):
            context_parts.append(f"\n{lb['top_anomalies']} :")
            for i, anom in enumerate(anomalies["top_anomalies"][:3], 1):
                context_parts.append(
                    f"  {i}. Source {anom['source_id']} (score: {anom['score']:.0f})",
                )
                context_parts.extend([f"     - {a['description']}" for a in anom["anomalies"][:2]])

    context = "\n".join(context_parts)

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": get_system_prompt_synthesis(lang)},
            {
                "role": "user",
                "content": f"{lb['analyze_instruction']} :\n\n{context}",
            },
        ],
        temperature=0.3,
    )

    return result or lb["fallback_error"]


async def interpret_anomaly(
    client: LLMClient,
    anomaly: dict[str, Any],
    *,
    lang: str = "fr",
) -> str:
    lang = _lang_or_default(lang)
    lb = _AGENT_LABELS[lang]

    if not client.is_available:
        return lb["fallback_unavailable_short"]

    known_keys = {"type", "severity", "sigma", "description", "source_id"}

    anom_type = html_escape(str(anomaly.get("type", lb["default_anomaly_type"])))
    severity = html_escape(str(anomaly.get("severity", "?")))
    sigma_val = anomaly.get("sigma", 0)
    sigma_str = f"{sigma_val:.1f}" if isinstance(sigma_val, (int, float)) else "?"
    description = html_escape(str(anomaly.get("description", "")))
    source_id = html_escape(str(anomaly.get("source_id", lb["default_source"])))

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

    prompt_parts.append(f"\n{lb['interpret_instruction']} :")
    prompt = "\n".join(prompt_parts)

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": get_system_prompt_anomaly(lang)},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1200,
    )

    return result or ""


async def parse_user_intent(
    client: LLMClient,
    query: str,
    *,
    lang: str = "fr",
) -> dict[str, Any]:
    lang = _lang_or_default(lang)

    if not client.is_available:
        return basic_intent_parsing(query, lang=lang)

    result = await client.chat_completion(
        messages=[
            {"role": "system", "content": get_system_prompt_intent(lang)},
            {"role": "user", "content": "<user_query>" + html_escape(query) + "</user_query>"},
        ],
        temperature=0,
    )

    if result:
        parsed = extract_json(result)
        if parsed:
            return parsed

    logger.warning("LLM intent parsing failed, falling back to regex")
    return basic_intent_parsing(query, lang=lang)


def basic_intent_parsing(query: str, *, lang: str = "fr") -> dict[str, Any]:  # noqa: ARG001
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

    # Match both FR "rayon" and EN "radius"
    radius_match = re.search(r"(?:rayon|radius)\s*[=:]\s*([\d.]+)", query_lower)
    if radius_match:
        result["radius_deg"] = float(radius_match.group(1))

    if "2mass" in query_lower:
        result["catalogs"].append("2mass")
    if "sdss" in query_lower:
        result["catalogs"].append("sdss")
    if "crossmatch" in query_lower or "cross-match" in query_lower:
        result["intent"] = "crossmatch"

    return result
