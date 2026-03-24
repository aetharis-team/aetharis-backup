"""Async LM Studio LLM client with retry logic."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import TYPE_CHECKING, Any

import lmstudio as lms
from fastapi import Request  # noqa: TC002 - needed at runtime by FastAPI
from lmstudio import LMStudioClientError, LMStudioTimeoutError

if TYPE_CHECKING:
    from backend.core.config import Settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Async LM Studio LLM client with retry logic."""

    def __init__(
        self,
        *,
        client: lms.AsyncClient | None,
        model: str,
        timeout: int = 60,
    ) -> None:
        self._client = client
        self._model = model
        self._timeout = timeout
        self._model_handle: Any = None
        self._provider: str | None = None

    @property
    def is_available(self) -> bool:
        return self._client is not None

    async def _get_model(self) -> Any:
        """Lazy init of the model handle."""
        if self._model_handle is None and self._client:
            self._model_handle = await self._client.llm.model(self._model)
        return self._model_handle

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

        chat = self._build_chat(messages)
        config = lms.LlmPredictionConfig(temperature=temperature, max_tokens=max_tokens)

        try:
            model = await self._get_model()
        except Exception as e:
            logger.error("Failed to acquire LLM model handle: %s", e)
            return None

        return await self._invoke_with_retry(model, chat, config)

    @staticmethod
    def _build_chat(messages: list[dict[str, str]]) -> lms.Chat:
        """Convert message list to lms.Chat object."""
        system_prompt = None
        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
                break

        chat = lms.Chat(system_prompt) if system_prompt else lms.Chat()
        for msg in messages:
            if msg["role"] == "user":
                chat.add_user_message(msg["content"])
            elif msg["role"] == "assistant":
                chat.add_assistant_response(msg["content"])
        return chat

    async def _invoke_with_retry(
        self, model: Any, chat: lms.Chat, config: lms.LlmPredictionConfig, max_retries: int = 3
    ) -> str | None:
        """Invoke model with retry on transient errors."""
        for attempt in range(max_retries):
            try:
                result = await asyncio.wait_for(
                    model.respond(chat, config=config),
                    timeout=self._timeout,
                )
                return extract_response_content(result.content)
            except (LMStudioClientError, LMStudioTimeoutError) as e:
                if attempt < max_retries - 1:
                    delay = 2**attempt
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
            except TimeoutError:
                logger.error(
                    "LLM inference timed out after %ds (attempt %d/%d)",
                    self._timeout,
                    attempt + 1,
                    max_retries,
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
        """Test actual connectivity to LM Studio server."""
        if not self._client:
            return {"connected": False, "error": "No client configured"}
        try:
            loaded = await self._client.list_loaded_models(namespace="llm")
            model_ids = []
            for handle in loaded:
                info = await handle.get_info()
                model_ids.append(info.identifier)
            return {"connected": True, "models": model_ids}
        except Exception:
            logger.warning("LLM health check failed", exc_info=True)
            return {"connected": False, "error": "LLM service unavailable"}

    async def get_status(self) -> dict[str, Any]:
        """Get LLM service status by actually checking server reachability."""
        if not self._client:
            return {
                "available": False,
                "error": "No LLM configured. Enable local LLM in settings.",
            }
        health = await self.check_health()
        if not health["connected"]:
            return {
                "available": False,
                "provider": self._provider or "lmstudio",
                "model": self._model,
                "error": health.get("error", "LLM server unreachable"),
            }
        return {
            "available": True,
            "provider": self._provider or "lmstudio",
            "model": self._model,
        }


def get_lms_client(request: Request) -> lms.AsyncClient | None:
    """FastAPI dependency: retrieve the singleton LMS client from app state."""
    return getattr(request.app.state, "lms_client", None)


def create_llm_client(
    settings: Settings,
    *,
    lms_client: lms.AsyncClient | None = None,
) -> LLMClient:
    """Factory: creates LLMClient from Settings.

    If lms_client is provided, it will be used directly.
    Otherwise, a new AsyncClient is created (caller manages lifecycle).
    """
    if settings.use_local_llm:
        if lms_client is None:
            lms_client = lms.AsyncClient(api_host=settings.llm_local_url)
        llm = LLMClient(
            client=lms_client,
            model=settings.llm_local_model,
            timeout=settings.llm_timeout,
        )
        llm._provider = "lmstudio"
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
        result: dict | None = json.loads(content.strip())  # type: ignore[assignment]  # json.loads returns Any, narrowed by caller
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
