"""Tests for backend.shared.llm.prompts -- system prompt templates (bilingual)."""

import pytest

from backend.shared.llm.prompts import (
    SYSTEM_PROMPT_ADQL,
    SYSTEM_PROMPT_ANOMALY,
    SYSTEM_PROMPT_INTENT,
    SYSTEM_PROMPT_SYNTHESIS,
    get_system_prompt_adql,
    get_system_prompt_anomaly,
    get_system_prompt_intent,
    get_system_prompt_synthesis,
)

pytestmark = pytest.mark.unit


# -- Backward-compatible constants (default = "fr") ---------------------------


class TestPromptTemplates:
    """Basic validation of prompt constants."""

    def test_adql_prompt_not_empty(self):
        assert len(SYSTEM_PROMPT_ADQL) > 100

    def test_adql_prompt_mentions_gaia(self):
        assert "gaia" in SYSTEM_PROMPT_ADQL.lower()


class TestAnomalyPrompt:
    """Validate SYSTEM_PROMPT_ANOMALY has required domain context."""

    def test_contains_anomaly_type_definitions(self):
        for keyword in ["photometric", "astrometric", "color", "missing"]:
            assert keyword.lower() in SYSTEM_PROMPT_ANOMALY.lower()

    def test_contains_output_structure(self):
        for section in ["Hypothese", "Contexte", "Verification", "Interet"]:
            assert section.lower() in SYSTEM_PROMPT_ANOMALY.lower()

    def test_allows_detailed_response(self):
        assert "80 mots" not in SYSTEM_PROMPT_ANOMALY
        assert "ULTRA-CONCISE" not in SYSTEM_PROMPT_ANOMALY


class TestPromptReminders:
    """Verify prompt hardening reminders are present."""

    def test_synthesis_prompt_has_final_reminder(self):
        assert "RAPPEL FINAL" in SYSTEM_PROMPT_SYNTHESIS
        assert "Resume :" in SYSTEM_PROMPT_SYNTHESIS

    def test_anomaly_prompt_has_final_reminder(self):
        assert "RAPPEL FINAL" in SYSTEM_PROMPT_ANOMALY
        assert "Hypothese principale" in SYSTEM_PROMPT_ANOMALY

    def test_intent_prompt_has_json_reminder(self):
        assert "RAPPEL" in SYSTEM_PROMPT_INTENT
        assert "JSON valide" in SYSTEM_PROMPT_INTENT

    def test_adql_prompt_has_select_reminder(self):
        assert "commence directement par SELECT" in SYSTEM_PROMPT_ADQL


# -- Backward compatibility: constants == get_*("fr") -------------------------


class TestBackwardCompatibility:
    """Constants must be identical to calling the function with default lang."""

    def test_adql_constant_matches_default(self):
        assert SYSTEM_PROMPT_ADQL == get_system_prompt_adql()
        assert SYSTEM_PROMPT_ADQL == get_system_prompt_adql("fr")

    def test_synthesis_constant_matches_default(self):
        assert SYSTEM_PROMPT_SYNTHESIS == get_system_prompt_synthesis()
        assert SYSTEM_PROMPT_SYNTHESIS == get_system_prompt_synthesis("fr")

    def test_anomaly_constant_matches_default(self):
        assert SYSTEM_PROMPT_ANOMALY == get_system_prompt_anomaly()
        assert SYSTEM_PROMPT_ANOMALY == get_system_prompt_anomaly("fr")

    def test_intent_constant_matches_default(self):
        assert SYSTEM_PROMPT_INTENT == get_system_prompt_intent()
        assert SYSTEM_PROMPT_INTENT == get_system_prompt_intent("fr")


# -- Bilingual prompts: FR vs EN ----------------------------------------------


class TestBilingualSynthesis:
    @pytest.mark.parametrize("lang", ["fr", "en"])
    def test_has_final_reminder(self, lang):
        prompt = get_system_prompt_synthesis(lang)
        assert "RAPPEL FINAL" in prompt

    def test_fr_contains_french_sections(self):
        prompt = get_system_prompt_synthesis("fr")
        assert "Resume :" in prompt
        assert "Points cles :" in prompt
        assert "Recommandations :" in prompt
        assert "en francais" in prompt

    def test_en_contains_english_sections(self):
        prompt = get_system_prompt_synthesis("en")
        assert "Summary :" in prompt
        assert "Key points :" in prompt
        assert "Recommendations :" in prompt
        assert "in English" in prompt


class TestBilingualAnomaly:
    @pytest.mark.parametrize("lang", ["fr", "en"])
    def test_has_final_reminder(self, lang):
        prompt = get_system_prompt_anomaly(lang)
        assert "RAPPEL FINAL" in prompt

    def test_fr_contains_french_sections(self):
        prompt = get_system_prompt_anomaly("fr")
        assert "Hypothese principale :" in prompt
        assert "Contexte scientifique :" in prompt
        assert "Verification recommandee :" in prompt
        assert "Interet scientifique :" in prompt
        assert "Faible" in prompt
        assert "Moyen" in prompt
        assert "Eleve" in prompt

    def test_en_contains_english_sections(self):
        prompt = get_system_prompt_anomaly("en")
        assert "Main hypothesis :" in prompt
        assert "Scientific context :" in prompt
        assert "Recommended verification :" in prompt
        assert "Scientific interest :" in prompt
        assert "Low" in prompt
        assert "Medium" in prompt
        assert "High" in prompt


class TestBilingualAdql:
    @pytest.mark.parametrize("lang", ["fr", "en"])
    def test_mentions_gaia(self, lang):
        prompt = get_system_prompt_adql(lang)
        assert "gaia" in prompt.lower()

    @pytest.mark.parametrize("lang", ["fr", "en"])
    def test_mentions_select(self, lang):
        prompt = get_system_prompt_adql(lang)
        assert "SELECT" in prompt

    def test_fr_has_french_instruction(self):
        prompt = get_system_prompt_adql("fr")
        assert "Reponds UNIQUEMENT" in prompt

    def test_en_has_english_instruction(self):
        prompt = get_system_prompt_adql("en")
        assert "Respond ONLY" in prompt


class TestBilingualIntent:
    @pytest.mark.parametrize("lang", ["fr", "en"])
    def test_has_json_schema(self, lang):
        prompt = get_system_prompt_intent(lang)
        assert '"intent"' in prompt
        assert "search_region" in prompt

    def test_fr_has_french_reminder(self):
        prompt = get_system_prompt_intent("fr")
        assert "RAPPEL" in prompt
        assert "JSON valide" in prompt

    def test_en_has_english_reminder(self):
        prompt = get_system_prompt_intent("en")
        assert "REMINDER" in prompt
        assert "valid JSON" in prompt


# -- Fallback: unsupported lang defaults to "fr" ------------------------------


class TestLangFallback:
    def test_unsupported_lang_falls_back_to_fr(self):
        assert get_system_prompt_synthesis("de") == get_system_prompt_synthesis("fr")
        assert get_system_prompt_anomaly("ja") == get_system_prompt_anomaly("fr")
        assert get_system_prompt_adql("zh") == get_system_prompt_adql("fr")
        assert get_system_prompt_intent("ru") == get_system_prompt_intent("fr")
