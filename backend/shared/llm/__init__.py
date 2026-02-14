"""LLM integration -- async client, agents, and prompt templates."""

from backend.shared.llm.agents import (
    interpret_anomaly,
    natural_language_to_adql,
    parse_user_intent,
    synthesize_results,
)
from backend.shared.llm.client import (
    LLMClient,
    create_llm_client,
    extract_code_block,
    extract_json,
    extract_response_content,
)
from backend.shared.llm.prompts import (
    SYSTEM_PROMPT_ADQL,
    SYSTEM_PROMPT_ANOMALY,
    SYSTEM_PROMPT_INTENT,
    SYSTEM_PROMPT_SYNTHESIS,
)

__all__ = [
    "SYSTEM_PROMPT_ADQL",
    "SYSTEM_PROMPT_ANOMALY",
    "SYSTEM_PROMPT_INTENT",
    "SYSTEM_PROMPT_SYNTHESIS",
    "LLMClient",
    "create_llm_client",
    "extract_code_block",
    "extract_json",
    "extract_response_content",
    "interpret_anomaly",
    "natural_language_to_adql",
    "parse_user_intent",
    "synthesize_results",
]
