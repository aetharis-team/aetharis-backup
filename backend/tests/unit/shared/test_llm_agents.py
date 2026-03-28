"""Tests for backend.shared.llm.agents -- LLM agent functions (bilingual)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.shared.llm.agents import (
    basic_intent_parsing,
    interpret_anomaly,
    natural_language_to_adql,
    parse_user_intent,
    synthesize_results,
)
from backend.shared.llm.client import LLMClient

pytestmark = pytest.mark.unit


def _make_llm(*, available: bool = True, response: str | None = "ok") -> LLMClient:
    """Create a mock LLMClient backed by lmstudio SDK mocks."""
    if not available:
        return LLMClient(client=None, model="test", timeout=60)

    mock_client = AsyncMock()
    mock_model = AsyncMock()
    mock_result = MagicMock()
    mock_result.content = response
    mock_model.respond.return_value = mock_result
    mock_client.llm.model.return_value = mock_model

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
            llm,
            "find stars",
            context={"ra": 180, "dec": 45, "radius": 0.5},
        )
        assert result is not None

    async def test_validates_ra_dec_range(self):
        llm = _make_llm()
        with pytest.raises(ValueError, match="RA must be between"):
            await natural_language_to_adql(
                llm,
                "find stars",
                context={"ra": 400, "dec": 0},
            )
        with pytest.raises(ValueError, match="Dec must be between"):
            await natural_language_to_adql(
                llm,
                "find stars",
                context={"ra": 0, "dec": -100},
            )

    async def test_unavailable_returns_none(self):
        llm = _make_llm(available=False)
        result = await natural_language_to_adql(llm, "find stars")
        assert result is None

    @pytest.mark.parametrize("lang", ["fr", "en"])
    async def test_lang_parameter_accepted(self, lang):
        llm = _make_llm(response="```sql\nSELECT * FROM gaia\n```")
        result = await natural_language_to_adql(llm, "find stars", lang=lang)
        assert result is not None
        assert "SELECT" in result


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
            llm,
            "query",
            {"total_sources": 100},
            anomalies=anomalies,
        )
        assert result == "Synthese des resultats"

    async def test_without_anomalies(self):
        llm = _make_llm(response="Summary")
        result = await synthesize_results(
            llm,
            "query",
            {"total_sources": 50, "magnitude_range": "10-18"},
        )
        assert result == "Summary"

    async def test_unavailable_returns_fallback_message(self):
        llm = _make_llm(available=False)
        result = await synthesize_results(llm, "query", {"total_sources": 50})
        assert "LLM" in result or "non configure" in result

    @pytest.mark.parametrize("lang", ["fr", "en"])
    async def test_unavailable_fallback_per_lang(self, lang):
        llm = _make_llm(available=False)
        result = await synthesize_results(llm, "query", {"total_sources": 50}, lang=lang)
        if lang == "fr":
            assert "non configure" in result
        else:
            assert "not configured" in result

    @pytest.mark.parametrize("lang", ["fr", "en"])
    async def test_error_fallback_per_lang(self, lang):
        llm = _make_llm(response=None)
        result = await synthesize_results(llm, "query", {"total_sources": 50}, lang=lang)
        if lang == "fr":
            assert "Erreur" in result
        else:
            assert "Error" in result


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
        result = await interpret_anomaly(llm, anomaly)
        assert result == "Interpretation"

    async def test_error_returns_empty_string(self):
        llm = _make_llm(response=None)
        result = await interpret_anomaly(llm, {"type": "test"})
        assert result == ""

    async def test_unavailable_returns_fallback(self):
        llm = _make_llm(available=False)
        result = await interpret_anomaly(llm, {"type": "test"})
        assert "LLM" in result or "non configure" in result

    @pytest.mark.parametrize("lang", ["fr", "en"])
    async def test_unavailable_fallback_per_lang(self, lang):
        llm = _make_llm(available=False)
        result = await interpret_anomaly(llm, {"type": "test"}, lang=lang)
        if lang == "fr":
            assert "non configure" in result
        else:
            assert "not configured" in result

    @pytest.mark.parametrize("lang", ["fr", "en"])
    async def test_lang_parameter_accepted(self, lang):
        llm = _make_llm(response="Interpretation")
        result = await interpret_anomaly(
            llm, {"type": "photometric", "sigma": 3.0}, lang=lang
        )
        assert result == "Interpretation"


# -- parse_user_intent ---------------------------------------------------------


class TestParseUserIntent:
    async def test_valid_json_parsed(self):
        llm = _make_llm(
            response='{"intent": "search_object", "object_name": "M31"}',
        )
        result = await parse_user_intent(llm, "etoiles autour de M31")
        assert result["intent"] == "search_object"
        assert result["object_name"] == "M31"

    async def test_llm_fails_falls_back_to_regex(self):
        llm = _make_llm(response=None)
        result = await parse_user_intent(llm, "etoiles autour de M31")
        assert result["intent"] == "search_object"
        assert result["object_name"] is not None

    @pytest.mark.parametrize("lang", ["fr", "en"])
    async def test_lang_parameter_accepted(self, lang):
        llm = _make_llm(
            response='{"intent": "search_object", "object_name": "M31"}',
        )
        result = await parse_user_intent(llm, "stars around M31", lang=lang)
        assert result["intent"] == "search_object"


# -- basic_intent_parsing -----------------------------------------------------


class TestBasicIntentParsing:
    def test_extracts_object_names(self):
        assert basic_intent_parsing("etoiles autour de M31")["object_name"] == "M31"
        assert basic_intent_parsing("NGC 1234 crossmatch")["object_name"] == "NGC1234"
        assert basic_intent_parsing("IC10 data")["object_name"] == "IC10"

    def test_extracts_coordinates(self):
        result = basic_intent_parsing("ra=180.5 dec=-30.2 rayon=0.5")
        assert result["intent"] == "search_region"
        assert result["ra"] == 180.5
        assert result["dec"] == -30.2
        assert result["radius_deg"] == 0.5

    def test_detects_crossmatch(self):
        result = basic_intent_parsing("crossmatch gaia 2mass")
        assert result["intent"] == "crossmatch"
        assert "2mass" in result["catalogs"]

    def test_radius_matches_french_rayon(self):
        result = basic_intent_parsing("ra=180 dec=45 rayon=0.5")
        assert result["radius_deg"] == 0.5

    def test_radius_matches_english_radius(self):
        result = basic_intent_parsing("ra=180 dec=45 radius=0.5")
        assert result["radius_deg"] == 0.5

    @pytest.mark.parametrize("lang", ["fr", "en"])
    def test_lang_parameter_accepted(self, lang):
        result = basic_intent_parsing("etoiles autour de M31", lang=lang)
        assert result["intent"] == "search_object"
        assert result["object_name"] == "M31"

    def test_default_lang_is_fr(self):
        """Calling without lang is equivalent to lang='fr'."""
        assert basic_intent_parsing("M31") == basic_intent_parsing("M31", lang="fr")
