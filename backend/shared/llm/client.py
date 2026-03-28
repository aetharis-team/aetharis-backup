"""Async LM Studio LLM client with retry logic and auto-reconnection."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
import time
from typing import TYPE_CHECKING, Any

import lmstudio as lms
from fastapi import Request  # noqa: TC002 - needed at runtime by FastAPI
from lmstudio import LMStudioClientError, LMStudioTimeoutError

if TYPE_CHECKING:
    from collections.abc import Callable

    from backend.core.config import Settings

logger = logging.getLogger(__name__)

# Délai minimum entre deux tentatives de reconnexion (secondes)
LMS_RECONNECT_COOLDOWN = 60.0


class LLMClient:
    """Async LM Studio LLM client with retry logic."""

    def __init__(
        self,
        *,
        client: lms.AsyncClient | None,
        model: str,
        timeout: int = 60,
        on_client_lost: Callable[[], None] | None = None,
    ) -> None:
        self._client = client
        self._model = model
        self._timeout = timeout
        self._model_handle: Any = None
        self._provider: str | None = None
        self._on_client_lost = on_client_lost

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

    async def _invalidate_client(self) -> None:
        """Signale que le client SDK est inutilisable (déconnexion détectée).

        Ferme le client en best-effort et notifie le callback pour que
        app.state.lms_client soit remis à None (reconnexion lazy au prochain appel).
        """
        if self._client:
            with contextlib.suppress(Exception):
                await self._client.aclose()
        if self._on_client_lost:
            self._on_client_lost()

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
                    )
                    await self._invalidate_client()
                    return None
            except TimeoutError:
                # TimeoutError est un sous-type de OSError -- doit être catché avant
                logger.error(
                    "LLM inference timed out after %ds (attempt %d/%d)",
                    self._timeout,
                    attempt + 1,
                    max_retries,
                )
                return None
            except (ConnectionError, OSError) as e:
                logger.error(
                    "LLM connection lost (attempt %d/%d): %s",
                    attempt + 1,
                    max_retries,
                    e,
                )
                await self._invalidate_client()
                return None
            except Exception as e:
                logger.exception(
                    "LLM chat completion failed (non-transient): %s",
                    e,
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


async def _connect_lms(api_host: str) -> lms.AsyncClient | None:
    """Tente de créer et connecter un AsyncClient LM Studio.

    Encapsule la logique : création + __aenter__().
    Retourne None si la connexion échoue (dégradation gracieuse).
    """
    try:
        client = lms.AsyncClient(api_host=api_host)
        await client.__aenter__()
        logger.info("Reconnexion LLM réussie vers %s", api_host)
        return client
    except (ConnectionError, OSError) as e:
        logger.warning("Impossible de joindre LM Studio à %s : %s", api_host, e)
        return None
    except Exception:
        logger.warning("Échec connexion LLM vers %s", api_host, exc_info=True)
        return None


async def get_lms_client(request: Request) -> lms.AsyncClient | None:
    """FastAPI dependency: retrieve the singleton LMS client from app state.

    Si le client est None (boot raté ou déconnexion), tente une reconnexion
    lazy avec cooldown de 60s et double-checked locking via asyncio.Lock.
    """
    state = request.app.state
    client = getattr(state, "lms_client", None)
    if client is not None:
        return client

    # Pas de settings -> reconnexion impossible
    settings = getattr(state, "_lms_settings", None)
    if settings is None or not settings.use_local_llm:
        return None

    # Vérifier le cooldown avant d'acquérir le lock
    last_attempt = getattr(state, "_lms_last_reconnect_attempt", 0.0)
    if (time.monotonic() - last_attempt) < LMS_RECONNECT_COOLDOWN:
        return None

    lock: asyncio.Lock | None = getattr(state, "_lms_reconnect_lock", None)
    if lock is None:
        return None

    async with lock:
        # Double-checked locking : re-vérifier après acquisition
        if state.lms_client is not None:
            return state.lms_client

        # Re-vérifier le cooldown (un autre task a pu tenter entre-temps)
        if (time.monotonic() - state._lms_last_reconnect_attempt) < LMS_RECONNECT_COOLDOWN:
            return None

        state._lms_last_reconnect_attempt = time.monotonic()
        new_client = await _connect_lms(settings.llm_local_url)
        if new_client is not None:
            state.lms_client = new_client
        return new_client


def get_on_client_lost(request: Request) -> Callable[[], None]:
    """FastAPI dependency: retourne un callback pour invalider le client LMS.

    Le callback met app.state.lms_client = None, déclenchant la reconnexion
    lazy au prochain appel de get_lms_client.
    """

    def _invalidate() -> None:
        request.app.state.lms_client = None
        logger.warning("Client LMS invalidé -- reconnexion lazy au prochain appel")

    return _invalidate


def create_llm_client(
    settings: Settings,
    *,
    lms_client: lms.AsyncClient | None = None,
    on_client_lost: Callable[[], None] | None = None,
) -> LLMClient:
    """Factory: creates LLMClient from Settings.

    If lms_client is provided (initialized via async context manager), it will
    be used directly.  If None, LLMClient is created without a backing client
    (is_available=False) so callers degrade gracefully.

    on_client_lost: callback appelé quand le client SDK est détecté comme
    inutilisable (déconnexion). Permet d'invalider app.state.lms_client.
    """
    if settings.use_local_llm:
        llm = LLMClient(
            client=lms_client,
            model=settings.llm_local_model,
            timeout=settings.llm_timeout,
            on_client_lost=on_client_lost,
        )
        llm._provider = "lmstudio"
        return llm

    return LLMClient(
        client=None,
        model=settings.llm_local_model,
        timeout=settings.llm_timeout,
    )


# -- Helpers -------------------------------------------------------------------


_SECTION_HEADERS: dict[str, list[str]] = {
    "fr": [
        "Hypothese principale",
        "Contexte scientifique",
        "Verification recommandee",
        "Interet scientifique",
        "Resume",
        "Points cles",
        "Recommandations",
    ],
    "en": [
        "Main hypothesis",
        "Scientific context",
        "Recommended verification",
        "Scientific interest",
        "Summary",
        "Key points",
        "Recommendations",
    ],
}


def _build_section_regex() -> re.Pattern[str]:
    """Build a compiled regex matching all known section headers (FR + EN)."""
    all_headers: list[str] = []
    for headers in _SECTION_HEADERS.values():
        all_headers.extend(headers)
    pattern = "|".join(re.escape(h) for h in all_headers)
    return re.compile(rf"^({pattern})\s*:", re.MULTILINE)


_SECTION_RE = _build_section_regex()


def extract_response_content(content: str | None, *, lang: str = "fr") -> str:  # noqa: ARG001
    if content is None:
        return ""

    content = content.strip()
    if not content:
        return ""

    # Strip <think>...</think> reasoning blocks
    if "</think>" in content:
        content = content.split("</think>")[-1].strip()

    # Strip numbered reasoning blocks before known section headers (FR + EN)
    section_match = _SECTION_RE.search(content)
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


def extract_json(content: str) -> dict[str, Any] | None:
    content = extract_response_content(content)

    if content.startswith("```"):
        parts = content.split("```")
        if len(parts) > 1:
            content = parts[1]
            if content.startswith("json"):
                content = content[4:]

    try:
        result: dict[str, Any] | None = json.loads(content.strip())
        return result
    except json.JSONDecodeError:
        logger.warning(
            "Initial JSON parse failed (length=%d), trying fallback extraction",
            len(content),
        )
        match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", content)
        if match:
            try:
                result = json.loads(match.group())
                return result
            except json.JSONDecodeError:
                pass
        logger.warning(
            "Failed to parse JSON from LLM response (length=%d)",
            len(content),
        )
        return None
