"""Tests for backend.shared.llm.agents -- LLM agent functions."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.shared.llm.agents import (
    _basic_intent_parsing,
    interpret_anomaly,
    natural_language_to_adql,
    parse_user_intent,
    synthesize_results,
)
from backend.shared.llm.client import LLMClient


def _make_llm(*, available: bool = True, response: str | None = "ok") -> LLMClient:
    """Create a mock LLMClient."""
    mock_client = AsyncMock()
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = response
    mock_client.chat.completions.create.return_value = mock_response

    if not available:
        return LLMClient(client=None, model="test", timeout=60)
    return LLMClient(client=mock_client, model="test", timeout=60)


# -- natural_language_to_adql --------------------------------------------------


class TestNaturalLanguageToAdql:
    async def test_returns_extracted_code_block(self):
        llm = _make_llm(response="```sql\nSELECT * FROM gaia\n```")
        result = await natural_language_to_adql(llm, "find stars")
        assert result is not None
        assert "SELECT" in result

    async def test_with_coordinates_context(self):
        llm = _make_llm(response="```sql\nSELECT * FROM gaia\n```")
        result = await natural_language_to_adql(
            llm, "find stars", context={"ra": 180, "dec": 45, "radius": 0.5},
        )
        assert result is not None
        # Verify context was included in the prompt
        call_args = llm._client.chat.completions.create.call_args[1]  # type: ignore[union-attr]
        user_msg = call_args["messages"][1]["content"]
        assert "180" in user_msg

    async def test_validates_ra_dec_range(self):
        llm = _make_llm()
        with pytest.raises(ValueError, match="RA must be between"):
            await natural_language_to_adql(
                llm, "find stars", context={"ra": 400, "dec": 0},
            )
        with pytest.raises(ValueError, match="Dec must be between"):
            await natural_language_to_adql(
                llm, "find stars", context={"ra": 0, "dec": -100},
            )

    async def test_unavailable_returns_none(self):
        llm = _make_llm(available=False)
        result = await natural_language_to_adql(llm, "find stars")
        assert result is None


# -- synthesize_results --------------------------------------------------------


class TestSynthesizeResults:
    async def test_with_anomalies(self):
        llm = _make_llm(response="Synthese des resultats")
        anomalies = {
            "sources_with_anomalies": 5,
            "anomaly_rate": 10.5,
            "by_type": {"photometric": 3},
            "by_severity": {"high": 1},
            "top_anomalies": [
                {"source_id": "s1", "score": 80, "anomalies": [{"description": "test"}]},
            ],
        }
        result = await synthesize_results(
            llm, "query", {"total_sources": 100}, anomalies=anomalies,
        )
        assert result == "Synthese des resultats"

    async def test_without_anomalies(self):
        llm = _make_llm(response="Summary")
        result = await synthesize_results(
            llm, "query", {"total_sources": 50, "magnitude_range": "10-18"},
        )
        assert result == "Summary"

    async def test_unavailable_returns_fallback_message(self):
        llm = _make_llm(available=False)
        result = await synthesize_results(llm, "query", {"total_sources": 50})
        assert "LLM" in result or "non configure" in result


# -- interpret_anomaly ---------------------------------------------------------


class TestInterpretAnomaly:
    async def test_formats_details_in_prompt(self):
        llm = _make_llm(response="Interpretation text")
        anomaly = {
            "type": "photometric",
            "severity": "high",
            "sigma": 5.5,
            "description": "Mismatch",
        }
        result = await interpret_anomaly(llm, anomaly)
        assert result == "Interpretation text"

    async def test_includes_extra_fields(self):
        llm = _make_llm(response="Interpretation")
        anomaly = {
            "type": "photometric",
            "severity": "high",
            "sigma": 5.5,
            "description": "Gaia G=14.5 vs expected",
            "source_id": "12345",
            "gaia_g": 14.5,
            "delta_mag": 0.7,
        }
        await interpret_anomaly(llm, anomaly)
        call_args = llm._client.chat.completions.create.call_args[1]  # type: ignore[union-attr]
        user_msg = call_args["messages"][1]["content"]
        assert "14.5" in user_msg
        assert "0.7" in user_msg

    async def test_error_returns_fallback(self):
        llm = _make_llm(response=None)
        result = await interpret_anomaly(llm, {"type": "test"})
        assert "Erreur" in result or "interpretation" in result.lower()

    async def test_unavailable_returns_fallback(self):
        llm = _make_llm(available=False)
        result = await interpret_anomaly(llm, {"type": "test"})
        assert "LLM" in result or "non configure" in result


# -- parse_user_intent ---------------------------------------------------------


class TestParseUserIntent:
    async def test_valid_json_parsed(self):
        llm = _make_llm(
            response='{"intent": "search_object", "object_name": "M31"}',
        )
        result = await parse_user_intent(llm, "etoiles autour de M31")
        assert result["intent"] == "search_object"
        assert result["object_name"] == "M31"

    async def test_system_and_user_messages_sent(self):
        llm = _make_llm(
            response='{"intent": "search_object", "object_name": "M31"}',
        )
        await parse_user_intent(llm, "etoiles autour de M31")
        call_args = llm._client.chat.completions.create.call_args[1]  # type: ignore[union-attr]
        messages = call_args["messages"]
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"

    async def test_llm_fails_falls_back_to_regex(self):
        llm = _make_llm(response=None)
        result = await parse_user_intent(llm, "etoiles autour de M31")
        assert result["intent"] == "search_object"
        assert result["object_name"] is not None


# -- _basic_intent_parsing -----------------------------------------------------


class TestBasicIntentParsing:
    def test_extracts_object_names(self):
        assert _basic_intent_parsing("etoiles autour de M31")["object_name"] == "M31"
        assert _basic_intent_parsing("NGC 1234 crossmatch")["object_name"] == "NGC1234"
        assert _basic_intent_parsing("IC10 data")["object_name"] == "IC10"

    def test_extracts_coordinates(self):
        result = _basic_intent_parsing("ra=180.5 dec=-30.2 rayon=0.5")
        assert result["intent"] == "search_region"
        assert result["ra"] == 180.5
        assert result["dec"] == -30.2
        assert result["radius_deg"] == 0.5

    def test_detects_crossmatch(self):
        result = _basic_intent_parsing("crossmatch gaia 2mass")
        assert result["intent"] == "crossmatch"
        assert "2mass" in result["catalogs"]
