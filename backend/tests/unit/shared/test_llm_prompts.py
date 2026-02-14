"""Tests for backend.shared.llm.prompts -- system prompt templates."""

from backend.shared.llm.prompts import (
    SYSTEM_PROMPT_ADQL,
    SYSTEM_PROMPT_ANOMALY,
    SYSTEM_PROMPT_INTENT,
    SYSTEM_PROMPT_SYNTHESIS,
)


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
