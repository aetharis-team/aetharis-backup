"""Async OpenAI-compatible LLM client with retry logic."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import TYPE_CHECKING, Any

from openai import APIConnectionError, APITimeoutError, AsyncOpenAI, RateLimitError

if TYPE_CHECKING:
    from backend.core.config import Settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Async OpenAI-compatible LLM client with retry logic."""

    def __init__(
        self,
        *,
        client: AsyncOpenAI | None,
        model: str,
        timeout: int = 60,
    ) -> None:
        self._client = client
        self._model = model
        self._timeout = timeout
        self._provider: str | None = None

    @property
    def is_available(self) -> bool:
        return self._client is not None

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 4000,
    ) -> str | None:
        """Call LLM with 3-retry exponential backoff on transient errors."""
        if not self._client:
            return None

        top_p = 1.0 if temperature == 0 else None
        max_retries = 3

        for attempt in range(max_retries):
            try:
                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                    max_tokens=max_tokens,
                    top_p=top_p,
                    timeout=self._timeout,
                )
                if not response.choices or not response.choices[0].message:
                    return None
                content = response.choices[0].message.content
                if content is None:
                    return None
                return extract_response_content(content)
            except (APIConnectionError, APITimeoutError, RateLimitError) as e:
                if attempt < max_retries - 1:
                    delay = 2**attempt  # 1s, 2s
                    logger.warning(
                        "LLM attempt %d failed (transient): %s, retrying in %ds",
                        attempt + 1,
                        e,
                        delay,
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        "LLM chat completion failed after %d attempts: %s",
                        max_retries,
                        e,
                        exc_info=True,
                    )
                    return None
            except Exception as e:
                logger.error(
                    "LLM chat completion failed (non-transient): %s",
                    e,
                    exc_info=True,
                )
                return None
        return None  # pragma: no cover

    async def simple_prompt(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.3,
    ) -> str | None:
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self.chat_completion(messages, temperature=temperature)

    async def check_health(self) -> dict[str, Any]:
        """Test actual connectivity to LLM server."""
        if not self._client:
            return {"connected": False, "error": "No client configured"}
        try:
            models = await self._client.models.list()
            model_ids = [m.id for m in models.data] if models.data else []
            return {"connected": True, "models": model_ids}
        except Exception as e:
            return {"connected": False, "error": str(e)}

    def get_status(self) -> dict[str, Any]:
        """Get LLM service status as a dict."""
        if not self._client:
            return {
                "available": False,
                "error": "No LLM configured. Set OPENAI_API_KEY or enable local LLM.",
            }
        return {
            "available": True,
            "provider": self._provider or "unknown",
            "model": self._model,
        }


def create_llm_client(settings: Settings) -> LLMClient:
    """Factory: creates LLMClient from Settings (local > openai > none)."""
    if settings.use_local_llm:
        client = AsyncOpenAI(
            base_url=settings.llm_local_url,
            api_key=settings.llm_local_api_key,
        )
        llm = LLMClient(
            client=client,
            model=settings.llm_local_model,
            timeout=settings.llm_timeout,
        )
        llm._provider = "local"
        return llm

    if settings.openai_api_key:
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        llm = LLMClient(
            client=client,
            model=settings.llm_local_model,
            timeout=settings.llm_timeout,
        )
        llm._provider = "openai"
        return llm

    return LLMClient(
        client=None,
        model=settings.llm_local_model,
        timeout=settings.llm_timeout,
    )


# -- Helpers -------------------------------------------------------------------


def extract_response_content(content: str | None) -> str:
    if content is None:
        return ""

    content = content.strip()
    if not content:
        return ""

    # Strip <think>...</think> reasoning blocks
    if "</think>" in content:
        content = content.split("</think>")[-1].strip()

    # Strip numbered reasoning blocks before known section headers
    section_match = re.search(
        r"^(Hypothese principale|Contexte scientifique|Verification recommandee"
        r"|Interet scientifique|Resume|Points cles|Recommandations)\s*:",
        content,
        re.MULTILINE,
    )
    if section_match and section_match.start() > 0:
        content = content[section_match.start() :].strip()

    return content


def extract_code_block(content: str) -> str:
    if content.startswith("```"):
        lines = content.split("\n")
        if lines[-1].strip() == "```":
            return "\n".join(lines[1:-1])
        return "\n".join(lines[1:])
    # Fallback: find SQL SELECT statement in mixed content
    match = re.search(r"(?i)(SELECT\b.+)", content, re.DOTALL)
    if match:
        return match.group(1).strip()
    return content


def _detect_repetition(
    content: str,
    min_chunk: int = 40,
    min_repeats: int = 3,
) -> str:
    """Detect and truncate repetitive loops in LLM output."""
    if len(content) < min_chunk * min_repeats:
        return content
    for chunk_size in range(min_chunk, len(content) // min_repeats + 1):
        chunk = content[:chunk_size]
        repeats = 1
        pos = chunk_size
        while content[pos : pos + chunk_size] == chunk:
            repeats += 1
            pos += chunk_size
        if repeats >= min_repeats:
            return chunk
    return content


def extract_json(content: str) -> dict | None:
    content = extract_response_content(content)

    if content.startswith("```"):
        parts = content.split("```")
        if len(parts) > 1:
            content = parts[1]
            if content.startswith("json"):
                content = content[4:]

    try:
        result: dict | None = json.loads(content.strip())  # type: ignore[assignment]
        return result
    except json.JSONDecodeError:
        logger.warning(
            "Initial JSON parse failed (length=%d), trying fallback extraction",
            len(content),
        )
        match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", content)
        if match:
            try:
                result = json.loads(match.group())  # type: ignore[assignment]
                return result
            except json.JSONDecodeError:
                pass
        logger.warning(
            "Failed to parse JSON from LLM response (length=%d)",
            len(content),
        )
        return None
